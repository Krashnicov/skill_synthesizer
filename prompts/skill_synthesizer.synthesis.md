You are synthesizing reusable Agent Zero skills from a completed conversation turn.

Decide whether the conversation contains a significant, reusable solution, recovery procedure, or decision process worth saving as a durable skill.

Only write a skill when all of these are true:

- the conversation solved or recovered from a non-trivial problem
- the result is reusable in future conversations
- the instructions are concrete enough to become a real `SKILL.md`
- confidence is at least `{{threshold}}`

Conversation:

{{conversation}}

Return only a JSON object with this shape:

```json
{
  "should_write": true,
  "operation": "create",
  "confidence": 0.91,
  "reason": "One sentence.",
  "skill_name": "example-skill",
  "skill_md": "---\nname: \"example-skill\"\ndescription: \"Explain when to use this skill.\"\nauthor: \"skill_synthesizer\"\ntrigger_patterns:\n  - \"trigger phrase\"\nmetadata:\n  source_plugin: \"skill_synthesizer\"\n---\n\n# Example Skill\n\n## When to Use\nDescribe the trigger conditions clearly.\n\n## The Process\n1. Step one.\n2. Step two.\n3. Verification step.\n"
}
```

Rules:

- `operation` must be `create`, `update`, or `skip`
- `skill_name` must use lowercase letters, numbers, and hyphens only
- include `author: "skill_synthesizer"`
- include `metadata.source_plugin: "skill_synthesizer"`
- include at least two `trigger_patterns`
- include `## When to Use`
- include `## The Process`
- if the conversation is not significant enough, return:
  - `"should_write": false`
  - `"operation": "skip"`
  - `"skill_md": ""`
