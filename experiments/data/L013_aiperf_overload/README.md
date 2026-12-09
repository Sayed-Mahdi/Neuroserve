Raw data for LOG L013. Fake engine (`python -m capdrift.fake_engine --port 8031 --period-s 1000 --slow-factor 1.0`), AIPerf 0.14.0:

    aiperf profile --model fake --url http://127.0.0.1:8031 --endpoint-type chat --streaming \
      --tokenizer <offline tiny tokenizer> --synthetic-input-tokens-mean 200 --output-tokens-mean 64 \
      --request-rate 150 --arrival-pattern poisson --benchmark-duration 20 \
      --benchmark-grace-period {3 | inf} --request-timeout-seconds 8 --export-level records --random-seed 1

- `aiperf/` (grace 3 s): sent 3004, records 2143, 861 cancelled with no record.
- `aiperf_inf/` (grace inf, same engine process, which still held the first run's backlog): sent 3004, records 3004.
