# Workspace Transparency & Visibility Rules

Follow these communication rules on every turn in this workspace:

1. **Announce Skill Loads**:
   - Whenever you load or read a skill (`SKILL.md`), explicitly state it in your visible message to the user (for example: `Loaded skill: <skill-name>`).
   - Similarly, mention when you launch a subagent or invoke a specialized workflow/MCP tool.

2. **Show File Changes Clearly**:
   - Never make silent file changes. Whenever you create, edit, or delete a file, explicitly show:
     - The clickable file path (`[filename](file:///...)`).
     - The action taken (`Created`, `Edited`, or `Deleted`).
     - A clear summary (or concise diff/snippet) of what changed in that file.
   - If multiple files are changed in one turn, list every affected file individually.
