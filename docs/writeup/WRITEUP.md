# Badger Agents: mini-swe-agent on Qwen3.8-27B for Terminal-Bench 2.1

*A small agent loop, a handful of fixes aimed at failures we measured, and a lot of full runs to see through the noise.*

### Submission card

| Field | Value |
|---|---|
| code_url | https://github.com/khayyum04/badger_agent/tree/v1.0-submission (commit `e52eb31`) |
| scaffold | mini-swe-agent tool-call loop (one bash command per turn) + thinking cap with overrun recovery, a pre-submit checklist, and time awareness |
| model | Qwen/Qwen3.8-27B-FP8 |
| quantization | FP8 |
| reported_vram | 37.2 GB (`starter/scripts/estimate_vram.py`) |
| tb_score | 0.69663 |
| total_tokens | 156876044 |
| leaderboard_score | 0.69645 |
| gpu | ML+X hosted endpoint on UW–Madison campus GPUs (card not disclosed to us) |
| mean_wallclock_per_task | 11m 4s (agent time) |

Submitted run: `full-tb21-v3`, Terminal-Bench 2.1 (`terminal-bench/terminal-bench-2-1`), each task at its own time limit, no timeout multiplier.

## 1. Summary

We built our agent on mini-swe-agent, a minimal loop where the model returns one bash tool call per turn, and ran it on Qwen3.8-27B-FP8. On top of it we added a few fixes, each aimed at a failure we had counted in our runs: a cap on thinking per reply plus recovery when a reply gets cut off, a checklist the agent sees the first time it tries to submit, and the elapsed time shown after every command. On Terminal-Bench 2.1 at the default time limits, our three full runs scored 53, 55 and 62 of 89. We submit the 62 (tb_score 0.69663, 156,876,044 tokens, leaderboard 0.69645). The most important thing we learned is how noisy one run is: identical runs differ by about ±4 tasks, so we judged every change on full 89-task runs and kept almost none of our ideas.

## 2. Architecture

**Lifecycle of one task.** Harbor starts a fresh Docker container and calls our agent (`mini_agent/badger_mini/harbor_agent.py`). The model gets a short system prompt and the task text, and is told to work one bash command at a time. Each reply is a native `bash` tool call. We run it in the container with `environment.exec()`, wrapped in `timeout` so partial output survives a hang. The model sees the first and last 5,000 characters of the output, plus the minutes used so far. The full conversation is re-sent each turn. The task ends when the agent runs `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`, hits 200 steps, or hits the task's time limit.

**Model and serving.** Qwen/Qwen3.8-27B-FP8, a reasoning model, served by ML+X on an OpenAI-compatible endpoint and called through litellm. Context window 250K tokens; the model's default reasoning effort (`xhigh`); temperature 0.6. Endpoint settings live only in env files, never in code.

**What we added on top of mini-swe-agent** (all on by default in the submitted commit):

- **Thinking cap (8,192 tokens per reply).** Long hidden thinking was the main cause of timeouts. A reply that hits the cap with no command (an "overrun") used to be thrown away.
- **Overrun recovery.** After an overrun, the next request carries the start and end of the lost thinking, and the following reply gets the full budget. After two overruns in a row, one call goes out with thinking switched off. This ended the tasks that used to quit after five overruns in a row.
- **Time awareness.** Each command result shows minutes used, with one nudge at 10 minutes.
- **Submit check.** The first submit is answered with a short checklist instead: re-read every requirement (paths, formats, names), delete scratch files in the task's directories, change nothing the task didn't ask for. The second submit goes through.
- **Keep build outputs (added for run 3).** The checklist now also says: never delete build outputs the result needs, and don't run `git gc`/`prune`/`reflog expire` unless the task asks you to remove something from history.
- **Automatic thinking strip.** Once a request reaches 180K tokens, earlier thinking is no longer re-sent, so long tasks don't overflow the context window.
- **No benchmark lookup.** One prompt line: don't search online for Terminal-Bench or its solutions (the agent once found and copied a published solution).
- **Output cap.** Command output over 1M characters is cut before mini-swe-agent stores it. One task once printed a raw disk image and made a 1.2 GB trajectory file.

Errors are shown to the model as command output; the loop never stops on a failed command. A reply with no tool call gets a short retry note.

## 3. What we tried

Roughly in order. Every number is a full 89-task run unless noted (Figure 1).

![Every full run](fig1_runs.png)
*Figure 1. Every full 89-task run we made. Grey: Terminal-Bench 2.0 development runs. Blue and orange: the final rules (TB 2.1, default time limits).*

**Starter agent → mini-swe-agent (40 → 52).** The organizers' starter ReAct agent passed 40/89. Our September failure analysis found many tasks lost to replies with no parsable command and to lost context. mini-swe-agent uses native tool calls and a cleaner loop; its first full run passed 52.

**Token work (dropped).** Under the original scoring, tokens dominated the score, so we built tool-output offloading and history trimming/self-compaction. Self-compaction cut tokens by two thirds but cost passes (41/89). Around October 6 the rule changed so the token penalty is capped below one task. From then on we optimized passes only.

**Thinking cap + time awareness (48).** On 34 slow tasks the cap took passes from 2 to 7 of 28. The full run scored 48, but 16 tasks flipped between two otherwise similar runs, so we couldn't call it worse.

**All fixes together (56, 56, 57).** Adding the submit check, overrun recovery and the no-lookup line gave 56/89 twice and then 57: our stable baseline. Identical runs still flipped 24 tasks (12 each way), which is how we learned to distrust single runs.

**Five changes that didn't beat the baseline:**

- **Reasoning effort "medium": 49.** Faster, but more wrong answers (23 vs about 15).
- **Fresh-context reviewer at submit: about 55.** Same model, same blind spots: it saw a leftover binary and still said the output was a single file.
- **Telling the agent its time limit: about 51.** Timeouts didn't drop.
- **Changed-files report at submit: about 54.**
- **Thinking off after one overrun instead of two: 50.**

Three more ideas were dropped after measuring old runs instead of building them: loop detection (the agent rarely repeats itself), an edit tool (it already edits files in place), and a "reasoning sandwich" with more thinking at the start and end (almost all thinking happens mid-task).

**More time (61, not allowed).** Twice the time limit and 200 steps gave 61/89 on TB 2.0, and timeouts fell from 13–17 to 8. In December the organizers required default time limits and TB 2.1, so this run doesn't count. We kept the 200-step limit, which is allowed.

**Final rules (53, 55, 62).** Run 1 was the baseline moved to TB 2.1 with default limits: 53. Run 2 added the automatic thinking strip: 55. It switched on in 4 tasks and won none of them, so the +2 was noise. Run 3 added the keep-build-outputs line: 62. Both tasks it targeted passed (`sqlite-with-gcov` and `sanitize-git-repo`), a real gain of 2. Compared with run 2, 14 tasks flipped to pass and 7 to fail, and the new line can only explain those 2. The checklist text is the only difference between the runs, and the agent sees it only at its first submit. 5 of the other 12 new passes had timed out in run 2 without ever reaching it. In the other 7, the agent already had the right answer when the checklist appeared: it only listed files and submitted. So the rest of the jump is run-to-run variation, helped by a faster server that day (14.7 s per step vs 16.4–16.9 in runs 1–2).

## 4. Results

**Submitted:** `full-tb21-v3`, commit `e52eb31`, 62/89, tb_score 0.69663, 156,876,044 tokens, leaderboard 0.69645, 14 timeouts, no other errors. Command (from the repo root, on WSL2):

```bash
N_CONCURRENT=2 ./mini_agent/scripts/run_full.sh --job-name full-tb21-v3 --environment-build-timeout-multiplier 6
./mini_agent/scripts/score.sh mini_agent/jobs/full-tb21-v3
```

The build-timeout multiplier only gives Docker longer to build task images; the agent's time limits are the defaults.

**How confident are we in 62?** Our three TB 2.1 runs, with nearly the same agent, scored 53, 55 and 62. The cleanup fix is worth about 2 tasks; the rest of the gap between runs is variation (Section 3). We expect a re-run of the submitted version to land in the high 50s, below 62.

![Outcomes](fig2_outcomes.png)
*Figure 2. How each TB 2.1 run ended. Wrong answers fell from 19–20 to 13 in run 3; timeouts stayed at 14–17.*

**Patterns across runs.** Across five runs at the default time limits (three on 2.0, the first two on 2.1), 35 tasks passed every time, 15 never passed, and 39 passed only sometimes. Those 39 decide the score. Many of them pass 3–4 times in 5 and fail on a bad run, so the agent's consistency matters more than any single capability. The 15 never-pass tasks are mostly very long builds or training jobs that time out: Doom for MIPS, Caffe on CIFAR-10, GPT-2 code golf, the QEMU tasks.

**Tokens** (Figure 3). We use about 1.6–2.0M tokens per task, about 97% of it the re-sent history. Under the capped penalty this costs 0.00018, under a fiftieth of one task, so we never traded passes for tokens.

![Score vs tokens](fig3_tokens.png)
*Figure 3. Passes vs total tokens, one point per full run. No configuration bought passes with tokens except the banned 2× time.*

## 5. Failure analysis

**Cleaning up the evidence (`sqlite-with-gcov`, `sanitize-git-repo`).** These were the failures our own checklist caused, which made them the easiest to fix. Told to delete "files you created to build or test", the agent in `sqlite-with-gcov` deleted the `.gcno` and `.o` files, and the test found no coverage data. In `sanitize-git-repo` it ran `git reflog expire --expire=now --all && git gc --prune=now` to tidy up after rewriting history, which deleted the original commits the test looks up (it failed this way in two runs). One extra checklist sentence fixed both in run 3. It's worded so that `git-leak-recovery`, which *needs* `git gc` to purge a secret, still passed.

**Right effort, wrong answer (`bn-fit-modify`, `extract-elf`).** `bn-fit-modify` passed all five earlier runs, then in run 3 learned a Bayesian network with two wrong edges and submitted it. `extract-elf` passed all three TB 2.0 runs but found 0% of the expected values in all three TB 2.1 runs. The agent's own checks pass in both cases; it checks that its program runs, not that the output matches what the grader expects. A fresh-context reviewer (Section 3) didn't help, because it shares the model's blind spots. We think this is mostly a model limit.

**Out of steps on a long build (`compile-compcert`).** This passed 4 of 5 earlier runs. In run 3 the agent used all 200 steps fighting `make` timestamps: it touched thousands of `.vo` files so `make` wouldn't rebuild the Coq proofs, re-checked the build plan again and again, then tried to download a packaged binary and build `dune` from source. In runs 1 and 2 it passed in 83–89 steps and 16–19 minutes of its 40-minute limit, so run 3 got stuck rather than ran short. We don't have a tested fix; a step budget is just one more limit a stuck agent can hit.

## 6. Borrowed and built

**Borrowed:**
- The organizers' starter agent, task lists and setup docs.
- mini-swe-agent 2.4.6 (MIT, SWE-agent team) as our loop.
- Harbor for running and grading.
- Langfuse for comparing runs.
- Ideas from LangChain's Terminal-Bench harness post (pre-submit checklist, time warnings, loop detection, reasoning sandwich). We measured each before adopting it, and kept the first two.
- The other team BadgerForge's peer-review draft showed us that WSL's clock can drift and shorten time limits.

**Built:**
- Every switch in Section 2, with 108 offline tests.
- Run, subset and scoring scripts.
- A Langfuse exporter that uploads each run's per-task results.
- 20+ dated research notes with the numbers behind every decision (`docs/research/`).

**Reusable by other teams:** the overrun-recovery logic (it works for any reasoning model behind an OpenAI-style API), the Langfuse exporter, and the subset/scoring scripts.

## 7. Limitations and next steps

- **Noise is our biggest limitation.** ±4 tasks per run means we couldn't confirm any single change worth fewer than about 5 tasks, and we only had one run per change. With more time we would run each version 3× on the 72 tasks with limits of 30 minutes or less, and only scale winners to all 89.
- **Timeouts (14–17 per run).** These are the largest fixable group. 2× time showed many timed-out tasks are solvable with more time. Under fixed limits that means a faster model: Laguna S 2.1 (MoE, 8B active, fits 96 GB at 4-bit) should decode several times faster than a 27B dense model, at a small published accuracy cost.
- **Confident wrong answers.** Same-model review doesn't catch them. A check that runs the deliverable the way a grader would (exact paths and formats) is our best untested idea.
- **Harness vs model.** We only ran one model on one harness, so we can't separate how much of the 62 is the harness. The organizers' suggested 2×2 (two models × our agent and the starter loop) is the experiment we'd run next.

## 8. Team contributions

- **Mukhriz Hazli:** thinking cap, overrun recovery, submit check, time-limit experiments, all full benchmark runs on the team laptop, failure analysis, research notes and this writeup. [TODO: edit]
- **Khayyum Abdul Kadir:** moved the team to mini-swe-agent (prototype fork and PR #12), self-compaction and reasoning stripping, repo maintenance and reviews. [TODO: edit]
- **Ahmad Al Hinai:** [TODO]
- **Yaseen Alhabsi:** [TODO]
