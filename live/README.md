# Live paper trading records

Each strategy has its own folder, written by the scheduled job. `equity.csv` gets one
row per trading day and `orders.csv` lists the orders sent. If a file named `HALTED`
appears, the safety limit was hit. The job will only sell until a person deletes it.
