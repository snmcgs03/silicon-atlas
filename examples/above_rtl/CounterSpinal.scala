// An 8-bit enable counter in SpinalHDL (Scala), turned into Verilog (Silicon Atlas, Volume 25).
// Build with sbt and SpinalHDL 1.10 or later:  sbt "runMain CounterSpinal"
import spinal.core._

case class CounterSpinal(width: Int) extends Component {
  val io = new Bundle {
    val en  = in  Bool()
    val out = out UInt(width bits)
  }
  val r = Reg(UInt(width bits)) init(0)
  when(io.en) { r := r + 1 }
  io.out := r
}

object CounterSpinal extends App {
  SpinalVerilog(CounterSpinal(8))
}
