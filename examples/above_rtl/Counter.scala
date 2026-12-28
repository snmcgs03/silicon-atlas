// An 8-bit enable counter in Chisel (Scala), turned into SystemVerilog (Silicon Atlas, Volume 25).
// Build with sbt and Chisel 6 or later (which uses CIRCT's firtool):  sbt "runMain Counter"
import chisel3._
import circt.stage.ChiselStage

class Counter(width: Int) extends Module {
  val io = IO(new Bundle {
    val en  = Input(Bool())
    val out = Output(UInt(width.W))
  })
  val r = RegInit(0.U(width.W))      // register, reset to 0 by the implicit reset
  when(io.en) { r := r + 1.U }       // wraps at 2^width
  io.out := r
}

object Counter extends App {
  println(ChiselStage.emitSystemVerilog(new Counter(8)))
}
