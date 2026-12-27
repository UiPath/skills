# Direct Build Guide — a build request one session holds

What the user asked for is built in this session, with no genome and no other agent ([SKILL.md § When a Genome Comes First](../../SKILL.md#when-a-genome-comes-first)). The questions are the same as before a genome, and they are settled before anything is built; what is left out is the document in between and its approval.

## Read Plan

| Phase | Condition | Read |
|---|---|---|
| start | — | [genome-questions-guide.md](genome-questions-guide.md) § What settles an entry and § What no single step shows |
| start | a description, a document or an SDD | [author-guide.md](../author/author-guide.md) § Step 1, § Step 2 and § Step 3; of its § Read Plan the rows whose condition holds for skill mapping and component placement, platform availability, product selection, the tenant's libraries and the formats of documents, and no other |
| start | an SDD | [genome-from-sdd-guide.md](../author/genome-from-sdd-guide.md) § Author from an agreed SDD, item 1, for what stops the build of one |
| start | another framework's export or UiPath projects | [course-extraction-guide.md](../extract/course-extraction-guide.md) § 1. Read the source and § 2. Ask everything in one list; of its § Read Plan the rows for the source, the deployed state, the questions of a refactor and a suspected defect, and no other |

## Steps

### 1. Look, place and ask

As those steps say: the files, the application or the source first, then the projects and the skill that builds each, then every question in one message. The message opens with what is understood, in place of any line about a genome, and says that the automation is built once the questions are answered, and that a genome can be written first, for somebody who wants to read the whole before it is built. An SDD has settled its products, projects and rules: ask its open items, each by its id, with what it leaves out about the build.

Answers are checked as § What settles an entry states, and what they open is asked again, until nothing is open that decides what is written, sent, paid or skipped. Where an answer is somebody else's, nobody can reply or the request says to ask nothing, a technical choice takes what you would recommend, as a row of the planner's, and every other question stands under Open in the page of Step 2 with who answers it: name them, and stop before the build.

### 2. Write down what was decided

`<slug>-handoff/decisions.md`, beside the folder of the projects and never inside one: one page that says what neither the request nor the finished projects show, for the build now and for whoever changes the automation later.

```markdown
# {Name}: what was decided

Built from: {the request of YYYY-MM-DD, its files or the source, each with its path}

| # | Date | Decision | By | Why |
|---|---|---|---|---|
| D1 | {YYYY-MM-DD} | {an answer, or a choice of the planner, as a statement} | {role, or "the planner"} | {the reason} |

**Projects:** {each with its type, its template where it has one, and `{uipath-skill}`, in the order they are built; what passes between them, by name and type}

**The build may:** {which applications it can reach and with which data the robot may run on them; who may receive what a test sends; what may be created in the tenant}

**Open:** {none, or each question with who answers it; nothing is built while one stands here}
```

The rules of the work stay where they are, in the request, the documents or the source, and are not written out again. A rule an answer changed or added is a row.

### 3. Build

Invoke `uipath-genome` with `build "<DECISIONS_MD>"` and the request quoted verbatim, in this session. It builds from the request, its files or the source, and the decisions, checks the result against them and asks at its end whether to deploy. `uipath-genome` not installed → say that the build needs it, and stop.

When it is built, the closing message offers, in one line, to write the genome of the finished automation, for its documentation or a process map.
