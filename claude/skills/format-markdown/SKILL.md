---
name: format-markdown
description: Format plain or broken text as clean, readable markdown without changing a word. Infers structure from the text's meaning and layout, then adds headings, lists, tables, code spans and blocks, blockquotes and paragraph breaks. Works on text that lost its formatting when copied from chat output, a web page, a doc or an email, and on notes written with no formatting at all, in any language including Chinese. Use when the user asks to format, reformat, restore or tidy markdown, make a file or pasted text more readable, or says formatting was lost. Not for rewriting, summarising or translating prose.
argument-hint: "[path to a file | text | empty for the file open in the IDE]"
allowed-tools: Bash(cp *) Bash(mkdir *) Bash(python3 -I *)
---

# Format as markdown

Input: `$ARGUMENTS`. A path: format that file in place. Text in the message: format it and reply
with the result, written to a file only if the user names one. Empty: the file open in the IDE, or
the selected lines. If there is none, ask.

## The one hard rule

**Change structure, never content.** Every word, number, name and punctuation mark stays, in the
same order. Only markdown markup and whitespace may change: `#`, list markers, `|`, fences,
backticks, `>`, `**`, line breaks and blank lines. So:

- Don't reword, fix typos or grammar, translate, or normalise names, spelling or capitalisation.
- Don't add words: no invented titles, headings, summaries, labels or links.
- Don't delete anything, boilerplate and disclaimers included. Format them instead.
- Don't move text between sections, cells or list items.

A content change that would help, such as a heading the text lacks, goes in the report as a
suggestion. Don't apply it.

## Steps

1. **Save the original** for the check in step 4:
   `mkdir -p /tmp/format-markdown && cp "<file>" /tmp/format-markdown/original.md`.
   For text from the message, write it to that path first.
2. **Read it all and work out its outline** before changing anything: what the topics are, where
   each one starts, which parts are sequences, records, code or asides. Use meaning as well as
   layout; text written without formatting carries its structure only in its wording.
3. **Format.** Apply only what the text supports:

   | In the text | Format as |
   |---|---|
   | A short line without end punctuation that introduces what follows | `##` heading, `###` for a sub-topic under it. Below an existing H1, start at `##`. |
   | Ordered steps, or items introduced by ordinals (first, then, finally; 首先、然后、最后; 1、2、) | numbered list, keeping the ordinal words |
   | Parallel items, sentences or bullet glyphs (`•`, `◦`, `–`, `*`) | `-` list, nested items indented two spaces |
   | `[ ]`, `☐`, `☑` | `- [ ]`, `- [x]` |
   | Tab-separated or aligned columns, or records that repeat the same keys | table; empty cells stay empty |
   | Commands, file paths, identifiers, flags, config keys inside prose | inline code |
   | Multi-line code, shell sessions, JSON, YAML, logs, stack traces | fenced block, tagged with the language when it's clear |
   | A label that leads a line (`Note:`, `TODO:`, `重要：`) | bold the label |
   | Quotes, disclaimers, asides | `>` blockquote |
   | A run of text covering several topics | paragraphs split at topic shifts |
   | Hard wraps inside a sentence | joined into one line: with a space in English, none in Chinese or Japanese |

   Keep a short inline enumeration ("A, B and C") inline. Leave frontmatter and markup that is
   already valid as it is. Tidy whitespace: one blank line around headings, lists, tables and code
   blocks, no trailing spaces, no runs of blank lines, a single final newline.
4. **Check the text survived** and fix every difference it reports:
   `python3 -I ~/.claude/skills/format-markdown/check_text.py /tmp/format-markdown/original.md "<file>"`.
   It ignores markup and whitespace, so any difference it reports is a change of content.
5. **Report** briefly: the structure added (headings, lists, tables, code), that the check passed,
   and suggestions not applied, such as missing headings or a missing title. If the project has its
   own markdown conventions, such as frontmatter rules, name them here rather than applying them.
