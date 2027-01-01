# Live paper trading records

`equity.csv` gets one row per trading day, written by the scheduled job. If a file
named `HALTED` appears, the safety limit was hit. The job will only sell until a
person deletes it.
