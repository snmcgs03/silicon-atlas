#!/usr/bin/env bash
# Volume 6/16 SoC-lead checks: SDC lint (and a negative with an input delay removed), the SoC performance/QoS
# model, and the metal-only ECO with its equivalence proof. Writes build/soclead_tests.txt.
cd "$(dirname "$0")/.."; mkdir -p build
python3 tools/sdc/sdc_check.py | tee build/sdc.txt
cp constraints/soc_top.sdc /tmp/sdc_neg.sdc && sed -i '/AXI_IN$/d' constraints/soc_top.sdc
python3 tools/sdc/sdc_check.py > build/sdc_neg.txt; cp /tmp/sdc_neg.sdc constraints/soc_top.sdc; cat build/sdc_neg.txt
python3 tools/perf/soc_perf.py > build/perf.txt; tail -1 build/perf.txt
[ -f build/pd/tt.json ] || tests/run_pd.sh > /dev/null
python3 tools/pd/eco.py | tail -1
ok=1; grep -q "SDC PASS" build/sdc.txt || ok=0; grep -q "unconstrained" build/sdc_neg.txt || ok=0; grep -q "1 passed" build/eco_tests.txt || ok=0
echo "soclead          $ok passed $((1-ok)) failed   ($(cut -c1-60 build/sdc.txt); SDC negative caught; QoS model; $(sed 's/.*(//; s/)$//' build/eco_tests.txt | cut -c1-80))" > build/soclead_tests.txt
cat build/soclead_tests.txt
