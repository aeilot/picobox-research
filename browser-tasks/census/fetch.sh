#!/bin/sh
# Download the public task lists the census reads into census/data/. The lists have moved on `main` since 2026-12-30 if counts differ.
set -eu
cd "$(dirname "$0")"; mkdir -p data; cd data
gh() { curl -fsSL "https://raw.githubusercontent.com/$1/HEAD/$2" -o "$3"; }
hf() { curl -fsSL "https://huggingface.co/datasets/$1/resolve/$2/$3" -o "$4"; }
gh web-arena-x/webarena config_files/test.raw.json webarena.json
for s in classifieds shopping reddit; do gh web-arena-x/visualwebarena config_files/vwa/test_$s.raw.json vwa_$s.json; done
gh MinorJerry/WebVoyager data/WebVoyager_data.jsonl webvoyager.jsonl
gh WebChoreArena/WebChoreArena BrowserGym/config_files/test_webchore.raw.json webchore.json
gh segev-shlomov/ST-WebAgentBench stwebagentbench/test.raw.json stweb.json
gh xlang-ai/OSWorld evaluation_examples/test_all.json osworld_all.json
hf Halluminate/WebBench main webbenchfinal.csv webbench.csv
hf iMeanAI/Mind2Web-Live main mind2web-live_test_20241024.json m2wlive_test.json
hf iMeanAI/Mind2Web-Live main mind2web-live_train_20240528.json m2wlive_train.json
hf AssistantBench/AssistantBench main assistant_bench_v1.0_dev.jsonl ab_dev.jsonl
hf AssistantBench/AssistantBench main assistant_bench_v1.0_test.jsonl ab_test.jsonl
hf convergence-ai/webgames main test.jsonl webgames.jsonl
hf webarena-x/webarena-infinity-trajectories 73cf7f57a6ff61c95722a23bffdd9c1de4069bfe data/manifest.json inf.json
hf Lexmount/LexBench-WebArena-Replay 94a506b462855b43909ffcfb73421a101d7b16cf data/full-812-v1.jsonl lex.jsonl
curl -fsSL 'https://datasets-server.huggingface.co/statistics?dataset=osunlp/Mind2Web&config=default&split=train' -o st_m2w.json
