// verilator lint_off UNUSEDPARAM
// fpu_defs.svh : operation codes of the floating-point unit (included inside modules).
localparam logic [4:0] F_ADD = 5'd0,  F_SUB = 5'd1,  F_MUL = 5'd2,  F_DIV = 5'd3,  F_SQRT = 5'd4,
                       F_MADD = 5'd5, F_MSUB = 5'd6, F_NMSUB = 5'd7, F_NMADD = 5'd8,
                       F_MIN = 5'd9,  F_MAX = 5'd10, F_SGNJ = 5'd11, F_SGNJN = 5'd12, F_SGNJX = 5'd13,
                       F_EQ = 5'd14,  F_LT = 5'd15,  F_LE = 5'd16,  F_CLASS = 5'd17,
                       F_F2I = 5'd18, F_I2F = 5'd19, F_F2F = 5'd20, F_MVXF = 5'd21, F_MVFX = 5'd22;
localparam logic [2:0] RM_RNE = 3'd0, RM_RTZ = 3'd1, RM_RDN = 3'd2, RM_RUP = 3'd3, RM_RMM = 3'd4;
// verilator lint_on UNUSEDPARAM
