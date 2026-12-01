// Silicon Atlas, Volume 17: processes and synchronisation: fork/join variants, mailbox, semaphore, event.
module dv_threads;
  mailbox #(int) mb = new(2);      // bounded: put blocks when 2 items are waiting
  semaphore bus = new(1);          // one key: mutual exclusion
  event done;
  int log[$];
  task automatic producer(); for (int i = 1; i <= 4; i++) begin mb.put(i * 10); log.push_back(i); end endtask
  task automatic consumer(); int v; repeat (4) begin #3; mb.get(v); log.push_back(v); end ->done; endtask
  task automatic user(int id, int t); bus.get(1); #t; log.push_back(100 + id); bus.put(1); endtask
  initial begin
    fork producer(); consumer(); join          // join: wait for both
    wait (done.triggered);
    fork user(1, 2); user(2, 1); join          // the semaphore serialises them
    fork #5 log.push_back(-1); #1 log.push_back(-2); join_any   // join_any: first one wins
    disable fork;                              // kill the one still running
    #10;
    $display("log %p", log);
    if (log.size() == 11 && log[$] == -2 && log[8] == 101 && log[9] == 102) $display("PASS dv_threads");
    else $display("FAIL dv_threads");
    $finish;
  end
endmodule
