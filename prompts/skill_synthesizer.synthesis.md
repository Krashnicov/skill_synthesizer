Evaluate the conversation below for a reusable skill worth saving.

Write a skill when the conversation solved a non-trivial problem, the
result is reusable in future conversations, the instructions are
concrete enough to become a real SKILL.md, and confidence reaches
{{threshold}}.

Return one bare JSON object.
Use the create example or the skip example as the exact pattern.
Start with `{` and end with `}`.

Conversation:

{{conversation}}

Create example:

{
  "should_write": true,
  "operation": "create",
  "confidence": 0.91,
  "reason": "One sentence explaining the reusable solution.",
  "skill_name": "example-skill",
  "skill_md": "---\nname: \"example-skill\"\ndescription: \"Explain when and why to use this skill in future tasks.\"\nauthor: \"skill_synthesizer\"\ntrigger_patterns:\n  - \"first trigger phrase\"\n  - \"second trigger phrase\"\nmetadata:\n  source_plugin: \"skill_synthesizer\"\n---\n\n# Example Skill\n\n## When to Use\nDescribe the trigger conditions clearly.\n\n## The Process\n1. Step one.\n2. Step two.\n3. Verification step.\n"
}

Use this shape when writing a skill:

- operation is create or update
- skill_name uses lowercase letters, numbers, and hyphens only
- description is specific and at least one full sentence
- trigger_patterns contains at least two concrete triggers
- skill_md includes author: "skill_synthesizer"
- skill_md includes metadata.source_plugin: "skill_synthesizer"
- skill_md includes ## When to Use
- skill_md includes ## The Process
- skill_md is detailed enough to be actionable

Skip example:

{
  "should_write": false,
  "operation": "skip",
  "confidence": 0.0,
  "reason": "Brief note explaining why no reusable skill should be saved.",
  "skill_name": "",
  "skill_md": ""
}
