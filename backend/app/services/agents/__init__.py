"""The writer-critic loop (the evaluator-optimizer pattern) for one post.

Roles, each one prompt and one function:

  writer.write()        core message + brand context + channel rules + feedback -> one draft
  critic.review()       the brand checker (plain code) first, then a second model scores the
                        draft from 1 to 5 on five points and says what to fix
  orchestrator.run()    write -> check -> critique -> revise, at most three rounds, stopping
                        early when a draft passes; every step is saved to agent_steps

The human stays in charge: the Creator starts each run, can steer it with feedback, reads
every round, and decides what is sent for review. The pass rule is code, not a model's
opinion, so it is predictable (see critic.passes).
"""
