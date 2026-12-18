N ?= 20
RUN_ID ?= run1
LABEL ?= claude-code
DATASET = SWE-bench/SWE-bench_Verified

.PHONY: install sandbox select run grade report test

install:
	pip install -e ".[run,dev]"

sandbox:           ## build the Docker image the agent runs in
	docker build -t agent-eval-sandbox .

select:            ## sample $(N) tasks into results/tasks.jsonl
	python -m agent_eval.select_tasks -n $(N)

run: sandbox       ## run Claude Code on every task in the sandbox (resumable)
	python -m agent_eval.run_agent --label $(LABEL)

grade:             ## grade patches with each project's own tests (needs Docker)
	python -m swebench.harness.run_evaluation \
	  --dataset_name $(DATASET) \
	  --predictions_path results/predictions.jsonl \
	  --instance_ids $$(python -c "import json;print(' '.join(json.loads(l)['instance_id'] for l in open('results/tasks.jsonl')))") \
	  --max_workers 4 --run_id $(RUN_ID)

report:            ## write results/RESULTS.md
	python -m agent_eval.summarize --report logs/run_evaluation/$(RUN_ID)/results.json

test:
	pytest -q
