# Thinking Leap Repository Agreement

- This repository develops a cross-domain thinking protocol, not a permanent multi-agent orchestration layer.
- Favor the shortest reliable path. Never add a loop, agent, or external dependency merely to make the architecture look complete.
- Define a baseline and acceptance criteria before proposing a leap. Reframing must name the old and new units of work.
- Distinguish structural hypotheses, documented trials, self-reported metrics, and independently verified results.
- All changes to memory cards begin as hypotheses. No automatic promotion, deletion, production deployment or mutation of unrelated Skills.
- Any real claim of improvement needs a comparable baseline, recorded acceptance outcome, and externally checkable evidence. One paired observation is not causal proof.
- Prefer standard library Python, portable Windows-compatible commands and small reviewable files.
- Run `python -m unittest discover -s tests -v` for every code change.
- Preserve all previously authored files unless specifically authorized to migrate or overwrite them.
- Respond concisely in Chinese, report actual verification performed and remaining uncertainty.

## Goal Reframing (v0.3)

- Always distinguish the user's desired outcome from suggested and mandatory methods; retain the original user wording when proposing an alternative.
- A change to task decomposition or method may be suggested inside the original goal contract. Never silently substitute a new deliverable, lower the acceptance standard, or ignore user-mandated tools/processes.
- When a candidate would change the actual goal, label it separately and ask for explicit user approval before any execution.
- The `reframe` CLI reads self-reported conditions and approval references. Treat them as claims, not verified observations or authenticated permissions.
- Keep the no-shortcut fallback for straightforward tasks. The existence of a clever idea does not justify extra exploration or agents.

## Integrated Review (v0.4 beta)

- Keep one `thinking-leap` Skill and one `think` entry point. Research and context helpers are internal decision support, not resident agents.
- Default research limits: 8 total tool steps, 3 per question, 2 temporary parallel branches, at most one critical gap round. Carry actual usage forward; never reset the ledger to bypass a stop.
- Preserve original goals, mandatory methods, negations, numbers/units, entities, locked dialogue, provenance and conflicting evidence when reducing context. Only explicitly optional text may be removed automatically.
- Keep archives outside prompts. Use the target tokenizer for any token claim; an unknown encoding or a test counter must never become real token measurements.
- Offline preflight cannot authenticate approvals. The host applies existing user authorization and asks again only when new scope or a genuinely missing permission requires it.
- Report simulated fixtures, local token measurements, agent response observations and real production trials separately. Do not turn test counts into an efficacy claim.
- Retain the original licensing status unless the owner selects a license. Independent method references do not transfer third-party code rights.
