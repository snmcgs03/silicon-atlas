// mc_csr.sv : privileged state for an RV32 hart with M, S and U modes.
// Holds the current privilege mode, every implemented CSR, trap entry/return,
// delegation, interrupt selection, counters and the PMP registers.
// The core asks three kinds of questions:
//   1. CSR access: is this address legal right now, what does it read, write it.
//   2. Trap: here is a cause; where do I go and what state changes?
//   3. Interrupts: is one pending and enabled at the current privilege?
module mc_csr #(parameter int NPMP = 16, parameter logic [31:0] HARTID = 32'd0) (
  input  logic        clk, rst_n,
  // ---- CSR instruction port ----
  input  logic [11:0] addr,
  input  logic        we,               // write this cycle (already legal)
  input  logic        wr_intent,        // the instruction would write (for the read-only check)
  input  logic [31:0] wdata,
  output logic [31:0] rdata,
  output logic        illegal,          // access not allowed: raise illegal instruction
  // ---- trap / return ----
  input  logic        trap,             // take a trap this cycle
  input  logic        trap_irq,         // ... it is an interrupt
  input  logic [4:0]  trap_code,        // exception or interrupt number
  input  logic [31:0] trap_tval, trap_epc,
  output logic [31:0] trap_target,
  input  logic        mret, sret,       // execute xRET this cycle (already legal)
  output logic [31:0] ret_target,
  input  logic        dbg_enter,        // enter debug mode: privilege becomes M, no other CSR changes
  input  logic        dbg_ret,          // DRET: privilege becomes dbg_prv (dcsr.prv)
  input  logic [1:0]  dbg_prv,
  // ---- interrupts ----
  input  logic        mtip, msip, meip, seip_ext,
  input  logic        ssip_set, ssip_clr,                   // platform set / clear of mip.SSIP
  output logic        irq_pending,
  output logic [4:0]  irq_code,
  // ---- counters ----
  input  logic        instret,          // an instruction retired this cycle
  input  logic [8:1]  hpm_ev,           // performance events this cycle (mhpmevent value k counts hpm_ev[k])
  input  logic [63:0] mtime,
  // ---- state the rest of the core needs ----
  output logic [1:0]  priv,             // 3 = M, 1 = S, 0 = U
  output logic        st_mprv, st_sum, st_mxr, st_tvm, st_tw, st_tsr,
  output logic [1:0]  st_mpp,
  output logic        satp_mode,        // 1 = Sv32 translation
  output logic [21:0] satp_ppn,
  // ---- floating point (F, D): fcsr and mstatus.FS ----
  output logic [2:0]  frm_o,            // dynamic rounding mode
  output logic [1:0]  fs_o,             // 0 = off: FP instructions are illegal
  input  logic [4:0]  fflags_set,       // exception flags raised by an FP instruction (accrued)
  input  logic        fs_dirty,         // an FP instruction changed FP state
  // ---- vector (Zve32f): mstatus.VS ----
  output logic [1:0]  vs_o,             // 0 = off: vector instructions and vector CSRs are illegal
  input  logic        vs_dirty,         // a vector instruction changed vector state
  output logic [8*NPMP-1:0]  pmpcfg_o,     // entry k is pmpcfg_o[8*k +: 8]
  output logic [32*NPMP-1:0] pmpaddr_o     // entry k is pmpaddr_o[32*k +: 32]
);
  logic [7:0]  pmpcfg  [NPMP];
  logic [31:0] pmpaddr [NPMP];
  for (genvar g = 0; g < NPMP; g++) begin : g_pmp_out
    assign pmpcfg_o[8*g +: 8] = pmpcfg[g];
    assign pmpaddr_o[32*g +: 32] = pmpaddr[g];
  end
  localparam logic [1:0] M = 2'd3, S = 2'd1, U = 2'd0;
  // misa: MXL=1 (32-bit) and extensions A B C D F I M S U
  localparam logic [31:0] MISA = 32'h4000_0000 | (1<<0) | (1<<1) | (1<<2) | (1<<3) | (1<<5) | (1<<8) | (1<<12) | (1<<18) | (1<<20);

  // ---------------- state ----------------
  logic        mie_b, sie_b, mpie, spie, spp, mprv, sum, mxr, tvm, tw, tsr;
  logic [1:0]  mpp;
  logic [15:0] medeleg;
  logic [11:0] mideleg, mie_r;
  logic        ssip, stip, seip_sw;
  logic [31:0] mtvec, stvec, mepc, sepc, mcause, scause, mtval, stval, mscratch, sscratch;
  logic [2:0]  mcounteren, scounteren;
  logic        m_fiom, s_fiom;          // xenvcfg.FIOM: stored; an in-order single-port core orders I/O anyway
  logic [6:0]  mcountinhibit;          // bits 3-6: mhpmcounter3-6
  logic [63:0] hpmc [3:6];               // mhpmcounter3-6
  logic [3:0]  hpme [3:6];               // mhpmevent3-6: 0 = off, 1-8 = event (see mc_core.sv)
  logic [63:0] mcycle, minstret;
  logic        satp_m;
  logic [21:0] satp_p;

  assign st_mprv = mprv; assign st_sum = sum; assign st_mxr = mxr;
  assign st_tvm = tvm; assign st_tw = tw; assign st_tsr = tsr; assign st_mpp = mpp;
  assign satp_mode = satp_m; assign satp_ppn = satp_p;

  logic [1:0]  fs, vs;
  logic [4:0]  fflags;
  logic [2:0]  frm;
  assign frm_o = frm; assign fs_o = fs; assign vs_o = vs;
  wire [31:0] mstatus = {fs == 2'b11 || vs == 2'b11, 8'b0, tsr, tw, tvm, mxr, sum, mprv, 2'b0, fs, mpp, vs, spp, mpie, 1'b0, spie, 1'b0, mie_b, 1'b0, sie_b, 1'b0};
  localparam logic [31:0] SSTATUS_MASK = 32'h800C_6722;           // SIE SPIE SPP VS FS SUM MXR SD
  wire [11:0] mip = {meip, 1'b0, seip_sw | seip_ext, 1'b0, mtip, 1'b0, stip, 1'b0, msip, 1'b0, ssip, 1'b0};
  localparam logic [11:0] IRQ_MASK = 12'hAAA;                       // bits 1 3 5 7 9 11
  localparam logic [11:0] SIRQ     = 12'h222;                       // SSI STI SEI: delegable

  // ---------------- read / legality ----------------
  logic        exists;
  logic [4:0]  cnt_idx;
  always_comb begin
    exists = 1'b1; rdata = 32'b0;
    unique casez (addr)
      12'h300: rdata = mstatus;
      12'h310: rdata = 32'b0;                                       // mstatush (little-endian only)
      12'h301: rdata = MISA;
      12'h001: rdata = {27'b0, fflags};
      12'h002: rdata = {29'b0, frm};
      12'h003: rdata = {24'b0, frm, fflags};
      12'h302: rdata = {16'b0, medeleg};
      12'h303: rdata = {20'b0, mideleg};
      12'h304: rdata = {20'b0, mie_r};
      12'h305: rdata = mtvec;
      12'h306: rdata = {29'b0, mcounteren};
      12'h30A: rdata = {31'b0, m_fiom};                             // menvcfg: FIOM only (no other options)
      12'h31A: rdata = 32'b0;                                       // menvcfgh
      12'h340: rdata = mscratch;
      12'h341: rdata = mepc;
      12'h342: rdata = mcause;
      12'h343: rdata = mtval;
      12'h344: rdata = {20'b0, mip};
      12'b0011_101?_????: begin                                     // 0x3A0-0x3BF: PMP
        if (addr[4]) rdata = pmpaddr[addr[3:0]];
        else if (addr[3:2] == 2'b00)
          rdata = {pmpcfg[{addr[1:0],2'd3}], pmpcfg[{addr[1:0],2'd2}], pmpcfg[{addr[1:0],2'd1}], pmpcfg[{addr[1:0],2'd0}]};
        else exists = 1'b0;                                         // pmpcfg4-15 are RV64/64-entry only
      end
      12'b0011_001?_????: begin                                     // 0x320 mcountinhibit, 0x323-0x33F mhpmevent3-31 (zero)
        if (addr[4:0] == 5'd0) rdata = {25'b0, mcountinhibit[6:2], 1'b0, mcountinhibit[0]};
        else if (addr[4:0] >= 5'd3 && addr[4:0] <= 5'd6) rdata = {28'b0, hpme[addr[2:0]]};
        else exists = (addr[4:0] >= 5'd3);                          // mhpmevent7-31: read as zero
      end
      12'b1011_?00?_????: unique case (addr[4:0])                   // mcycle, minstret, mhpmcounter3-31 (zero), and -h
        5'd0:    rdata = addr[7] ? mcycle[63:32]   : mcycle[31:0];
        5'd2:    rdata = addr[7] ? minstret[63:32] : minstret[31:0];
        5'd1:    exists = 1'b0;                                     // no mtime CSR in M-mode
        5'd3, 5'd4, 5'd5, 5'd6: rdata = addr[7] ? hpmc[addr[2:0]][63:32] : hpmc[addr[2:0]][31:0];
        default: ;                                                  // mhpmcounter7-31(h): read as zero
      endcase
      12'hF11, 12'hF12, 12'hF13, 12'hF15: rdata = 32'b0;   // vendor, arch, implementation ids, configptr
      12'hF14: rdata = HARTID;                             // mhartid: this hart's number
      // ---- supervisor ----
      12'h100: rdata = mstatus & SSTATUS_MASK;
      12'h104: rdata = {20'b0, mie_r & mideleg};
      12'h105: rdata = stvec;
      12'h106: rdata = {29'b0, scounteren};
      12'h10A: rdata = {31'b0, s_fiom};                             // senvcfg: FIOM
      12'h140: rdata = sscratch;
      12'h141: rdata = sepc;
      12'h142: rdata = scause;
      12'h143: rdata = stval;
      12'h144: rdata = {20'b0, mip & mideleg};
      12'h180: rdata = {satp_m, 9'b0, satp_p};
      // ---- user counters ----
      12'b1100_?00?_????: unique case (addr[4:0])                   // cycle, time, instret, hpmcounter3-31 (zero), and -h
        5'd0:    rdata = addr[7] ? mcycle[63:32]   : mcycle[31:0];
        5'd1:    rdata = addr[7] ? mtime[63:32]    : mtime[31:0];
        5'd2:    rdata = addr[7] ? minstret[63:32] : minstret[31:0];
        default: ;
      endcase
      default: exists = 1'b0;
    endcase
  end

  always_comb begin
    cnt_idx = addr[4:0];
    illegal = !exists
           || (priv < addr[9:8])                                    // needs more privilege
           || (wr_intent && addr[11:10] == 2'b11)                   // read-only CSR
           || (addr == 12'h180 && priv == S && tvm)                 // satp trapped by TVM
           || (addr >= 12'h001 && addr <= 12'h003 && fs == 2'b00);  // fcsr with the FPU off
    if (addr[11:8] == 4'hC) begin                                   // counter access from S/U
      if (cnt_idx <= 5'd2 && priv < M && !mcounteren[cnt_idx[1:0]]) illegal = 1'b1;
      if (cnt_idx <= 5'd2 && priv == U && !scounteren[cnt_idx[1:0]]) illegal = 1'b1;
      if (cnt_idx > 5'd2 && priv < M) illegal = 1'b1;               // no hpm counters enabled
    end
  end

  // ---------------- interrupt selection ----------------
  // Priority: first everything destined for M, then for S; within each MEI MSI MTI SEI SSI STI.
  wire [11:0] pend = mip & mie_r;
  wire m_en = (priv != M) || mie_b;
  wire s_en = (priv == U) || (priv == S && sie_b);
  // Priority order MEI MSI MTI SEI SSI STI, packed as six 5-bit codes (first = highest).
  localparam logic [29:0] ORDER = {5'd11, 5'd3, 5'd7, 5'd9, 5'd1, 5'd5};
  function automatic [4:0] ord;
    input integer k;
    ord = ORDER[29 - 5*k -: 5];
  endfunction
  always_comb begin
    irq_pending = 1'b0; irq_code = 5'd0;
    for (int k = 5; k >= 0; k--)                                    // S-destined, lowest priority
      if (pend[ord(k)] && mideleg[ord(k)] && priv != M && s_en) begin irq_pending = 1'b1; irq_code = ord(k); end
    for (int k = 5; k >= 0; k--)                                    // M-destined overrides
      if (pend[ord(k)] && !mideleg[ord(k)] && m_en) begin irq_pending = 1'b1; irq_code = ord(k); end
  end

  // ---------------- trap destination ----------------
  wire to_s = (priv != M) && (trap_irq ? mideleg[trap_code] : medeleg[trap_code[3:0]] && trap_code < 5'd16);
  wire [31:0] tvec = to_s ? stvec : mtvec;
  assign trap_target = (tvec[0] && trap_irq) ? {tvec[31:2], 2'b00} + {25'b0, trap_code, 2'b00}
                                             : {tvec[31:2], 2'b00};
  assign ret_target = mret ? mepc : sepc;

  // ---------------- PMP write rules ----------------
  // An entry with L set ignores writes; so does pmpaddr[i] if entry i+1 is locked TOR.
  function automatic logic [7:0] pmpcfg_legal(input logic [7:0] v);
    logic [7:0] r;
    r = v & 8'h9F;                                                  // bits 6:5 reserved
    if (!r[0] && r[1]) r[2:0] = 3'b000;                              // W without R is reserved: no access
    pmpcfg_legal = r;
  endfunction

  // ---------------- sequential ----------------
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      priv <= M;
      {mie_b, sie_b, mpie, spie, spp, mprv, sum, mxr, tvm, tw, tsr} <= '0;
      fs <= 2'b00; vs <= 2'b00; fflags <= 5'b0; frm <= 3'b0;
      mpp <= M;
      medeleg <= '0; mideleg <= '0; mie_r <= '0; {ssip, stip, seip_sw} <= '0;
      mtvec <= '0; stvec <= '0; mepc <= '0; sepc <= '0; mcause <= '0; scause <= '0;
      mtval <= '0; stval <= '0; mscratch <= '0; sscratch <= '0;
      mcounteren <= '0; scounteren <= '0; mcountinhibit <= '0; m_fiom <= 1'b0; s_fiom <= 1'b0;
      mcycle <= '0; minstret <= '0; satp_m <= 1'b0; satp_p <= '0;
      for (int k = 3; k <= 6; k++) begin hpmc[k] <= '0; hpme[k] <= '0; end
      for (int k = 0; k < NPMP; k++) begin pmpcfg[k] <= '0; pmpaddr[k] <= '0; end
    end else begin
      // A CSR write to a counter replaces this cycle's increment.
      if (!mcountinhibit[0] && !(we && (addr == 12'hB00 || addr == 12'hB80))) mcycle <= mcycle + 64'd1;
      if (!mcountinhibit[2] && instret && !(we && (addr == 12'hB02 || addr == 12'hB82))) minstret <= minstret + 64'd1;
      for (int k = 3; k <= 6; k++)
        if (!mcountinhibit[k] && hpme[k] != 4'd0 && hpme[k] <= 4'd8 && hpm_ev[hpme[k][3:0]] &&
            !(we && (addr == 12'hB00 + 12'(k) || addr == 12'hB80 + 12'(k))))
          hpmc[k] <= hpmc[k] + 64'd1;

      if (fs_dirty) begin fflags <= fflags | fflags_set; fs <= 2'b11; end
      if (vs_dirty) vs <= 2'b11;
      if (ssip_set) ssip <= 1'b1; else if (ssip_clr) ssip <= 1'b0;   // platform (a CSR write below wins)
      if (dbg_enter) priv <= M;
      else if (dbg_ret) begin priv <= dbg_prv; if (dbg_prv != M) mprv <= 1'b0; end
      else if (trap) begin
        if (to_s) begin
          scause <= {trap_irq, 26'b0, trap_code}; sepc <= trap_epc; stval <= trap_tval;
          spp <= priv[0]; spie <= sie_b; sie_b <= 1'b0; priv <= S;
        end else begin
          mcause <= {trap_irq, 26'b0, trap_code}; mepc <= trap_epc; mtval <= trap_tval;
          mpp <= priv; mpie <= mie_b; mie_b <= 1'b0; priv <= M;
        end
      end else if (mret) begin
        priv <= mpp; mie_b <= mpie; mpie <= 1'b1; mpp <= U;
        if (mpp != M) mprv <= 1'b0;
      end else if (sret) begin
        priv <= spp ? S : U; sie_b <= spie; spie <= 1'b1; spp <= 1'b0; mprv <= 1'b0;
      end else if (we) begin
        unique casez (addr)
          12'h300: begin
            sie_b <= wdata[1]; mie_b <= wdata[3]; spie <= wdata[5]; mpie <= wdata[7]; spp <= wdata[8];
            if (wdata[12:11] != 2'b10) mpp <= wdata[12:11];        // WARL: 10 is not a mode
            mprv <= wdata[17]; sum <= wdata[18]; mxr <= wdata[19];
            tvm <= wdata[20]; tw <= wdata[21]; tsr <= wdata[22]; fs <= wdata[14:13]; vs <= wdata[10:9];
          end
          12'h100: begin sie_b <= wdata[1]; spie <= wdata[5]; spp <= wdata[8]; sum <= wdata[18]; mxr <= wdata[19]; fs <= wdata[14:13]; vs <= wdata[10:9]; end
          12'h001: begin fflags <= wdata[4:0]; fs <= 2'b11; end
          12'h002: begin frm <= wdata[2:0]; fs <= 2'b11; end
          12'h003: begin frm <= wdata[7:5]; fflags <= wdata[4:0]; fs <= 2'b11; end
          12'h302: medeleg <= wdata[15:0] & 16'hB3FF;                // not ecall-from-M (11), not 10/14
          12'h303: mideleg <= wdata[11:0] & SIRQ;
          12'h304: mie_r   <= wdata[11:0] & IRQ_MASK;
          12'h104: mie_r   <= (mie_r & ~mideleg) | (wdata[11:0] & mideleg);
          12'h305: mtvec   <= {wdata[31:2], 1'b0, wdata[1] ? mtvec[0] : wdata[0]};   // reserved MODE: keep old
          12'h105: stvec   <= {wdata[31:2], 1'b0, wdata[1] ? stvec[0] : wdata[0]};
          12'h306: mcounteren <= wdata[2:0];
          12'h30A: m_fiom <= wdata[0];
          12'h10A: s_fiom <= wdata[0];
          12'h106: scounteren <= wdata[2:0];
          12'h320: mcountinhibit <= {wdata[6:2], 1'b0, wdata[0]};
          12'h323, 12'h324, 12'h325, 12'h326: hpme[addr[2:0]] <= wdata[3:0];
          12'h340: mscratch <= wdata;
          12'h140: sscratch <= wdata;
          12'h341: mepc <= {wdata[31:1], 1'b0};
          12'h141: sepc <= {wdata[31:1], 1'b0};
          12'h342: mcause <= wdata;
          12'h142: scause <= wdata;
          12'h343: mtval <= wdata;
          12'h143: stval <= wdata;
          12'h344: begin ssip <= wdata[1]; stip <= wdata[5]; seip_sw <= wdata[9]; end
          12'h144: if (mideleg[1]) ssip <= wdata[1];
          12'h180: begin satp_m <= wdata[31]; satp_p <= wdata[21:0]; end
          12'hB00: mcycle[31:0]    <= wdata;
          12'hB80: mcycle[63:32]   <= wdata;
          12'hB02: minstret[31:0]  <= wdata;
          12'hB82: minstret[63:32] <= wdata;
          12'hB03, 12'hB04, 12'hB05, 12'hB06: hpmc[addr[2:0]][31:0]  <= wdata;
          12'hB83, 12'hB84, 12'hB85, 12'hB86: hpmc[addr[2:0]][63:32] <= wdata;
          12'b0011_1010_00??: for (int b = 0; b < 4; b++)
                                if (!pmpcfg[4*addr[1:0] + b][7])
                                  pmpcfg[4*addr[1:0] + b] <= pmpcfg_legal(wdata[8*b +: 8]);
          12'b0011_1011_????:
            if (!pmpcfg[addr[3:0]][7] &&
                !(addr[3:0] != 4'hF && pmpcfg[addr[3:0] + 4'd1][7] && pmpcfg[addr[3:0] + 4'd1][4:3] == 2'b01))
              pmpaddr[addr[3:0]] <= wdata;
          default: ;
        endcase
      end
    end
  end
endmodule
