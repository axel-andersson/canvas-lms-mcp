# Design: several courses

Status: draft, not implemented. Date: 2026-12-16.

## Problem

The server serves one course, set by `CANVAS_COURSE_ID`. Students take several courses and ask
things like "What is due this week?". The agent can't see which courses exist, and switching
course means restarting the server.

## Goals

1. A `courses` tool lists the student's courses, whether each is running, and whether it is
   indexed.
2. `course_overview`, `list_items` and `open` take a required `course`; `search` takes an
   optional one.
3. `canvas-mcp index --course ID` indexes one course at a time. Chunks already carry
   `course_id` ([search.md](search.md)).
4. By default the server serves every course the student is enrolled in. Tool schemas never
   depend on configuration.

## Non-goals

- Writing to Canvas.
- Indexing without being asked (see [Indexing](#indexing)).
- Groups and other contexts that are not courses.
- Cross-course questions in the report's evaluation dataset.
- Listing only the student's favourite courses (`/users/self/favorites/courses`). Deferred.

## Which courses

The server serves every course the student is enrolled in. `canvas-mcp serve --course ID`
(repeatable) limits it to the given courses. `CANVAS_COURSE_ID` is removed.

The limit is there for the experiments, not for students:

- Every question belongs to one course, and the server serves only that course. Finding the
  course is then a single `courses` call that lists one course, not a choice the agent can get
  wrong. Otherwise course selection would be an unmeasured variable that differs between setups.
- The runner already starts one server per question, so it passes `--course` from the question.
  The scope is recorded with the question, and one run can mix datasets from several courses.
- One index holds every course. The limit also scopes search, so other courses never reach the
  hits.
- Serving more courses than the question needs is a possible extra condition: it measures what
  choosing the course costs the agent.

## `courses` tool

```
- Natural language processing (DAT450) · course 41332 · LP2 2026 · running, ends 2027-01-17 · indexed 2026-12-10
- Algorithms (TDA507) · course 39876 · LP1 2026 · over
```

- Built from `GET /api/v1/courses` with `include[]=term` and `include[]=concluded`.
- **Status:** `over` if Canvas marks the course concluded or the enrolment completed. Otherwise
  the course's dates decide, or the term's if the course has none. With no dates, an active
  enrolment counts as `running`.
- Running courses first, then upcoming, then over. Courses that are over are listed because
  students ask about them.
- `indexed` appears only when search is on.

## The `course` parameter

The value is the Canvas course id. When the user names a course by its code (`DAT450`), the agent
finds the id with `courses`, which shows each course's code. Refs keep their format; the course is
passed as a separate argument: `open(ref="page:week-2", course="41332")`. Browse output,
`source_refs`, the refs in [source-links.md](source-links.md) and chunk ids keep their formats.

- **Required on `course_overview`, `list_items` and `open`.** They point at things in one course,
  and a ref only means something inside its course. The schema states the rule, and there is no
  default that could quietly point at the wrong course.
- **Optional on `search`,** where it narrows the scope instead of naming a target. Without it,
  search covers every served, indexed course and names the course on each hit. This removes
  course from search.md's non-goal of filters in the tool schema.
- Every tool's output starts with a line naming the course.
- **Cost in the experiments:** browse setups spend one `courses` call per question to learn the
  id; search-only setups can skip it. The call shows up in the tool-call and token counts. If it
  matters, the runner can give the course id in the prompt of every tool setup.
- **Rejected for now:** putting the course in the ref (`41332/page:week-2`). The agent could
  never forget the course, but every ref format would change.

## Architecture

- **Canvas:** a new `CanvasAccount(http)` has `list_courses()` and `course(id) -> CourseAPI`
  (cached per id). `CourseAPI` is already per course, so `endpoints/` gains only the course list.
- **Session:** holds a `CourseContext` (course and `ParseContext`) per course id, created on first
  use. `session.resolve(course)` returns the context, or a message for the agent if the course
  isn't served. The set of external URLs the agent may open stays shared
  across courses.
- **Config:** `course_id` is removed.
- **CLI:** `serve` takes `--course` (repeatable). `check` and `dump` require `--course`.
- **Links to other courses** stay "not available" at first (see step 6).

## Indexing

`canvas-mcp index --course ID` replaces only that course's chunks. `--course` is required, since
indexing every enrolled course would take long. The `meta` table records when each course was
indexed and how many items it has. Searching an unindexed course returns the command to run. The
server never indexes on its own: it takes minutes, and it's the student's call, not the agent's.

## Steps

One PR each, after step 1 of [search-plan.md](search-plan.md).

1. **Account client:** the course-list endpoint, `CanvasAccount`, the status rules, and a
   `canvas-mcp courses` command.
2. **`course` parameter:** `Session.resolve`, `serve --course`, removing `course_id` from
   `Settings` and `.env.example`, the parameter and output line on every tool, `--course` for
   `check` and `dump`. It touches shared files (`tools/`, `session.py`, `config.py`), so merge it
   when no browse branch is in flight.
3. **`courses` tool.**
4. **Index per course:** `index --course`, per-course entries in `meta`, search across courses,
   `indexed` in `courses`.
5. **Experiments**, after `feat/agent-loop` has merged: a `course` field on each question, written
   by `generate_questions.py`, and the runner passes it as `serve --course`.
6. **Links to other courses** (optional): the link names the course, so the agent can open it.

If step 1 of search-plan.md already gives the search tool a `course` parameter, its schema never
changes; otherwise it changes in step 4.
