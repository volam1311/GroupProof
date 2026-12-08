# GroupProof — Product & Technical Plan

## 1. Product overview

**GroupProof is a checked contribution statement for university group assignments.**

A student team connects the repository they already use, adds the work GitHub cannot see, and corrects the record where one event hides a second person. Before submission, each member checks their own section. GroupProof exports a statement that still links to the original pull request, review, issue, or document.

GroupProof is **not** a student-ranking system and does not decide grades. It does not rate teamwork behaviour, and it does not claim that commits, message counts, or hours worked measure effort or quality. Peer-rating tools already ask teammates to score each other. GroupProof keeps the link to the work instead.

### Core value proposition

> A contribution statement the team can check and hand in, traced to the repository and to the work that never became a commit.

### Target users

- University students on an assessed group assignment who have to explain who did what.
- Software and IT project teams whose work is split between GitHub and everything else: writing, research, design, testing, and coordination.

Tutors are not a primary user. Sharing a statement with teaching staff is a later, explicit team decision, and it has to comply with university policy.

### Initial focus

Start with software engineering and IT assignments, where one GitHub repository is a useful source. Manual evidence for non-code work is part of the first version, not a later add-on.

---

## 2. The problem

Near submission, a group has to say who did what. Two common tools leave a gap.

- **GitHub, and boards such as GitHub Projects, show repository work.** A pull request, a review, and an issue are already visible there. Work that never became a commit is not: test plans, research notes, meeting decisions, designs, and writing. A commit list also shows one GitHub account, even when two people did the work together.
- **University peer-assessment tools collect ratings, not evidence.** Systems such as CATME and WebPA ask teammates to score contribution or teamwork, and they can turn those ratings into feedback or an individual mark. They do not link a claim back to the pull request or the document.

A team can assemble the same statement by hand from the pull-request list plus a table in the report. That falls apart when the work is mixed, when one GitHub event belongs to two people, and when each person needs to check their section before it is handed in.

GroupProof is that statement. Tasks exist only as labels the evidence can hang on. The board stays in GitHub.

Students will not keep a second project tool open all semester. Repository events can arrive on their own. The questions that make the statement fair are asked twice, and only then: when a pull request or issue lands, and once more in a single sitting the night before submission. GroupProof does not try to create a weekly habit. A required check-in would be the chore people already skip, and it would not recover a document nobody still has.

---

## 3. How GroupProof works

### Step 1 — Open a project and invite the team

A student creates a project and enters:

- Assignment name and a short description.
- Course name (optional).
- Deadline, so the statement has a period.

The creator invites teammates with a link or email. Each person joins and confirms their account. Roles can be as simple as Owner and Member.

The team does not rebuild the assignment as a board. If they want a label for work that has no GitHub issue, they can add a short task such as "Write the test plan". Status, assignees, due dates, and acceptance criteria stay in GitHub or whatever board the team already uses.

### Step 2 — Connect the repository

Connect one GitHub repository with a GitHub App or a narrowly scoped OAuth integration. The team grants only the permissions the integration needs.

GroupProof records:

- Pull requests opened, updated, and merged.
- Reviews. A review is already a second person, so that person is named on the pull request without anyone typing it.
- `Co-authored-by` trailers, when a commit or pull request already has them. That name is added the same way.
- Issues opened, closed, and updated, where the team has chosen to include them.

Commits and pushes are detail on a branch or a pull request. They are not separate rows on the timeline. A list of commits does not describe a feature, and showing every push makes the product look like a contribution graph.

Use webhooks for new events. Backfill when the repository is first connected, and when a webhook is missed.

When a pull request is merged or an issue is closed, the event stays unsettled until someone answers one ordinary question: **who else should be on this?** The GitHub account is already filled in. Adding another person is the normal step, not a complaint against a teammate. Skip is allowed. The question is there while people still remember, not as a weekly reminder.

GroupProof stores the event, which account GitHub recorded, when it happened, and the URL. It does not read the diff, the hours, or the keystrokes to decide who wrote the change or whether the feature is correct, finished, or valuable. Those signals would only pretend to solve authorship.

**A GitHub event is evidence that something happened. It is not proof of quality, effort, or academic value, and it is not proof that the recorded account worked alone.**

### Step 3 — Add what GitHub cannot see

A member can attach evidence by hand:

- Document or spreadsheet links.
- Research notes and references.
- Meeting notes and decisions.
- Test results.
- Designs, diagrams, and presentations.
- Any other link that belongs in the statement.

Manual evidence is labelled as manually submitted. It is a first-class part of the statement, not a comment on a commit.

Google Drive, Microsoft Teams, and similar integrations can wait. They are not required for the first version. A pasted link is enough.

### Step 4 — Store one kind of evidence record

Every event becomes the same kind of record.

```json
{
  "project_id": "project_123",
  "contributor_ids": ["member_456", "member_789"],
  "actor_id": "member_456",
  "source": "github",
  "evidence_type": "pull_request_merged",
  "source_id": "repository/pr/32",
  "source_url": "https://github.com/example/repo/pull/32",
  "title": "Implement authentication endpoint",
  "description": "Merged authentication API implementation",
  "occurred_at": "2026-11-15T09:30:00Z",
  "task_id": "task_789",
  "verification_status": "source_verified"
}
```

The example is illustrative. Use real IDs and source URLs.

`actor_id` is the account GitHub recorded. The interface says that in those words: "GitHub recorded Alex." `contributor_ids` is who the team says was part of the work, and the interface says that separately: "The team also names James," or "No one else named yet." Those lists can differ. Adding a person does not rewrite the GitHub event.

Preserve:

- Original source and source identifier.
- Source URL, when there is one.
- Event time and ingestion time.
- The GitHub actor and any added contributors.
- Title, description, and the metadata needed to recognise the event.
- An optional task label.
- Verification and review status.

Do not store the diff or other unnecessary source content. Respect the provider's permissions, privacy settings, and retention rules.

### Step 5 — Attach evidence to a task only when it helps

A task is an optional label, not a workflow.

A link can be made in three ways:

1. **A person chooses it.** This is the normal case in the first version.
2. **A deterministic match.** The pull request or issue text cites a task or issue the team has agreed to trust. It still waits for confirmation unless the team has explicitly turned that rule on.
3. **An AI suggestion, later.** A title or description may overlap a task. That suggestion waits for a person. The model does not read the code and decide what the change achieved.

One piece of evidence can support more than one task. One task can include evidence from several people and several sources.

### Step 6 — Show what is still unsettled

The home screen names tasks and events. It never names a person who has little or nothing.

- This pull request has no task label.
- This pull request has no answer yet to "who else should be on this?"
- A suggestion is still waiting.
- A correction is still open.
- This task has only commits, and no pull request description or note.
- This task has no document yet. "Write the test plan" is missing a link. The line does not say who failed to add it.

A thin section belongs on that member's own draft, where they can fill it. It is not a row on the shared screen, and it is not a column of counts.

The timeline is the same evidence in time order. Filter by person, date, evidence type, source, and task. Every row opens the original pull request, review, issue, or document. The filter is for finding an event. It is not a leaderboard.

This screen is there so the statement can be finished. It is not a standup, and it does not report who is blocked, overdue, or inactive.

### Step 7 — Check the statement and export it

The statement is the product. A team can draft it for the whole assignment or for a date range.

It includes:

- The assignment and the period.
- Each member's section.
- The evidence under that person, including work they share with someone else. Shared work appears under each person named on it.
- The link back to GitHub or to the document.
- Anything still unsettled, so the team can see the gaps before they export.
- The words each member wrote or edited for their own section.

The night before submission is a designed sitting, not a sign that the product failed. The repository events are already there. The sitting walks the unsettled list: who is missing from this pull request, which task has no document, which correction is still open. That can recover a pairing and a link someone still has. It cannot recover a file nobody kept.

Each member reviews only their own section. They can add a missing person, fix a task, or edit a paragraph that overclaims. The original event stays in the log. Their section can be short. The export does not sort members by how many events they have, and it does not print a count beside a name.

Export Markdown in the first version. PDF or CSV can follow. The export distinguishes source-verified events, manually submitted evidence, and any draft wording a model produced. Each GitHub item keeps both sentences: who GitHub recorded, and who the team also named. Nothing in the export is a percentage, a rank, or a grade.

---

## 4. Main application features

### 4.1 Authentication and teams
- Sign up and sign in.
- Create a project and invite members.
- Remove a member.
- Project roles: Owner and Member. A Viewer role can wait.
- An audit trail for membership and permission changes.

### 4.2 Project setup
- Assignment name, description, and deadline.
- Optional task labels for work that has no GitHub issue.
- No task status, assignee workflow, or acceptance criteria.

### 4.3 Evidence collection
- Connect one GitHub repository.
- Verify webhook signatures and ingest pull request, review, and issue events.
- Backfill when the repository is connected or a delivery is missed.
- Keep commits attached to their branch or pull request, not as timeline rows.
- Copy review authors and `Co-authored-by` names onto the event when GitHub already has them.
- On merge or close, ask "who else should be on this?" and allow skip.
- Manual evidence links and notes.
- Evidence detail with the source link.
- Ignore duplicate deliveries.

### 4.4 Linking and correction
- A person links evidence to a task, or leaves it unlinked.
- Optional deterministic matching when the text cites a known task.
- AI matching only after a real team has used the export.
- Add another member from the "who else" question without changing the stored GitHub account.
- Show "GitHub recorded …" and "The team also names …" as separate lines.
- Confirmation and correction history. A dispute remains available when something else is wrong. Adding a person is not itself a dispute.

### 4.5 What is still unsettled, and the timeline
- The unsettled list described in step 6, written about tasks and events.
- No per-person empty state and no event totals on the shared screen.
- A chronological timeline with filters.
- Labels for source-verified, manually submitted, suggested, team-confirmed, and disputed evidence.
- A link to the original source on every row.

### 4.6 The contribution statement
- A draft grouped by member, with shared work repeated under each person named.
- Source links, including both authorship sentences on GitHub items.
- Each member checks and edits their own section. A short section is allowed.
- One pre-submission pass over the unsettled list.
- Markdown export, unsorted by volume.
- A snapshot of the export and who had checked it, once the first statement works.

---

## 5. AI — after the statement works, and never in charge of credit

Do not build AI into the first version. The statement has to be trustworthy before a model drafts any of it.

When a real team has exported a statement they were willing to hand in, the useful assist is narrow:

- Suggest a task from a pull request title and description. Return the suggested task, a short reason, a confidence level, and the evidence it used. A person confirms or rejects it.
- Draft a member's paragraph from evidence that is already confirmed. That member edits it and checks it. The export says the wording started as a draft.

Do not build a weekly project summary, a standup, or a chatbot whose job is to say who is behind. Those features ask the team to come back every week, and they slide toward judging people. If a later question feature exists, it may only answer from stored records, for example "what is not linked to a task?" It must not invent activity, and it must not infer that a quiet record means a weak contribution.

---

## 6. Suggested user interface

### Screen 1 — Projects
- The assignments this person belongs to.
- Deadline.
- How many items are still unsettled.
- Create a project.

### Screen 2 — Still to settle
- Project name, course, and deadline.
- Repository connection.
- The unsettled list, phrased as missing links and unanswered "who else" questions.
- The latest evidence.
- A way through to the statement.
- No names ranked by how much evidence they have.

### Screen 3 — Timeline
- Evidence in time order.
- Filters for person, source, type, task, and date.
- The original link and the verification label on each row.

### Screen 4 — Evidence
- "GitHub recorded …" and, separately, "The team also names …".
- The question "who else should be on this?", with skip.
- Optional task, with confirm or change.
- A correction that keeps the original event.
- The history of what happened to the record.

### Screen 5 — Contribution statement
- The document for the period.
- One section per member, in a stable order such as name, never by event count.
- The current member can edit and check their section, including a section that is still short.
- Shared evidence named under each person on it.
- Gaps written as tasks and events, carried over from the unsettled list.
- Export.

### Screen 6 — Task labels
- Optional labels, grouped if the team used a milestone word.
- Which evidence is attached, and whether a document or pull request is still missing.
- This is not a board. It has no status column and no "no one on the record" line.

---

## 7. Technical architecture

### Recommended stack

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | React + TypeScript + Tailwind CSS | Web application |
| Backend | Python + FastAPI | REST API and business logic |
| Database | PostgreSQL | Users, projects, evidence, statements |
| Background jobs | Redis + Celery / RQ, or a simpler worker at first | Webhook processing, sync, export snapshots |
| Integration | GitHub App + Webhooks | Repository events |
| AI | LLM API with structured outputs, later | Task suggestions and section drafts |
| File storage | S3-compatible storage, optional at first | Uploaded evidence and exports |
| Deployment | Docker | The same environment locally and in production |

### High-level architecture

```mermaid
flowchart TD
    U[Students] --> FE[React Frontend]
    FE --> API[FastAPI Backend]

    API --> DB[(PostgreSQL)]
    API --> JOBS[Background Job Queue]

    GH[GitHub App / Webhooks] --> WH[Webhook Endpoint]
    WH --> JOBS
    JOBS --> NORMALISE[Evidence Normalisation]
    NORMALISE --> DB

    API --> REPORT[Statement Generator]
    REPORT --> DB
    REPORT --> EXPORT[Markdown export]

    API --> AI[AI Assistance, later]
    AI --> DB
```

### Backend responsibilities

- Authenticate and authorise every project request.
- Verify GitHub webhook signatures.
- Process events asynchronously and idempotently, so retries do not duplicate evidence.
- Record failed jobs.
- Map GitHub accounts to GroupProof members, and keep the GitHub actor when the team adds someone else.
- Encrypt tokens and other secrets at rest.
- Audit evidence edits, links, corrections, and statement checks.
- Rate-limit endpoints and validate uploaded files.
- Use a transaction for a correction, a link, and a statement check.

### Data model

Core entities:

- `users`
- `projects`
- `project_members`
- `invitations`
- `tasks` — optional labels, without status or assignees
- `integrations`
- `evidence_records`
- `evidence_contributors` — the GitHub actor and anyone the team adds
- `evidence_task_links`
- `statements`
- `statement_sections` — one member's paragraph and whether they have checked it
- `audit_logs`

Relationships:

- A project has members, optional task labels, one connected repository in the first version, and many evidence records.
- An evidence record has one GitHub actor, when it came from GitHub, and one or more contributors.
- Evidence links to tasks through a separate table, so one event can support more than one task.
- A statement is a snapshot of the evidence and the checked sections at export time.

Do not model task status, a milestone tree, or a single `task_id` column on the evidence row.

---

## 8. Data integrity, fairness, and privacy

This is a product requirement.

### Activity is not quality, and it is not a score

- Do not show commit counts, lines of code, or time online as measures of contribution.
- Do not show an inactivity flag, an event count beside a name, or a sort by who has more evidence.
- Do not show a shared row that says a named person has nothing. Say which task or event is incomplete.
- Reviewing, testing, researching, designing, coordinating, and writing are valid evidence when someone puts them on the record.
- Work done by more than one person is shown under each of those people.
- Do not offer peer ratings, contribution percentages, or a grade adjustment.

### Labels

- **Source verified:** the event was retrieved from a connected source and the delivery checked out. On screen this is "GitHub recorded this account." It does not prove quality, and it does not prove that account worked alone.
- **Manually submitted:** a team member added it.
- **Suggested:** a match or a draft is waiting for a person. In the first version this is usually a citation match, not a model.
- **Team confirmed:** the relevant member has accepted the link or the section.
- **Disputed:** a member has asked for a correction.

### Corrections

- When a pull request merges or an issue closes, ask who else should be named. Skipping is allowed.
- Reviews and `Co-authored-by` trailers answer that question when GitHub already recorded the other person.
- A member can still add someone later, or flag a wrong task.
- Keep the original event. Write the addition to the audit log.
- Adding a person does not delete or rewrite the GitHub account.
- The statement shows who has checked their section.

### What stays unresolved

- A document that was never kept cannot be reconstructed the night before. The sitting can only attach what someone can still point to.
- A student who never gets named can still be missing. The product can ask, and it can copy a review or a trailer. It cannot make someone speak.
- Do not close that gap by reading diffs, hours, or keystrokes.

### Privacy and consent

- Explain what is collected before a repository is connected.
- Ask for the minimum permissions.
- Collect activity only from the repository the team connected.
- Do not collect private messages or unrelated personal activity.
- Each member can see the evidence that names them.
- Define how long evidence is kept and how a project is deleted.
- Do not show the statement to teaching staff unless the team explicitly shares it, and only in line with university policy. There is no tutor login in the first version.

---

## 9. MVP scope and development phases

Build the statement first. Do not add a source, a screen, or a model until a real team has tried to hand the export in.

### Phase 1 — A statement from one repository

- Authentication, a project, and invites.
- Connect one GitHub repository and verify webhook signatures.
- Receive one pull request and store it as evidence. Backfill enough history to show the same path.
- Copy a review author or a `Co-authored-by` trailer onto that event when one is present.
- Show it on the timeline and on the unsettled list as "no task label" or "who else should be on this?", not as a gap against a person.
- Add one manual evidence link, such as a test plan, and link it to a task label. If that label has no link, the unsettled line names the task.
- Add a second member from "who else should be on this?" The GitHub account line stays.
- Export Markdown that links to the originals, keeps both authorship sentences, and does not order people by how many items they have.

**Outcome:** A team can produce a short statement that includes repository evidence, one item GitHub does not have, and one correction.

### Phase 2 — Each person checks their section

- A paragraph per member, editable by that member.
- Checked or not checked, visible on the statement.
- Dispute and correction history on the evidence page.
- Store a snapshot of an export and who had checked it.

**Outcome:** The exported statement is one the team has had a chance to correct.

### Phase 3 — Use it on a real assignment

Do this before adding features.

- One student team uses GroupProof on a real assignment.
- Ask whether they would put the export in the report.
- Ask whether they would have opened it in week three, or only the night before submission.
- Fix identity mapping and any evidence that was wrong or missing.
- If they would only open it the night before, keep the product as a short end-of-assignment statement. Do not add weekly loops to change that.

**Outcome:** A decision about whether the statement is worth extending.

### Phase 4 — Only what that team needed

Possible follow-ups, chosen from what the team actually lacked:

- Clearer filters.
- A citation rule for pull requests that name a task.
- A second repository.
- PDF export.

**Outcome:** The statement is easier to finish. The product has not become a board.

### Phase 5 — After the statement is in use

- Task suggestions and drafted paragraphs, with a person confirming both.
- Google Drive or Docs, if manual links were not enough.
- Microsoft Teams or another chat source, only for messages the team explicitly attaches. Never a private-message import.
- A tutor-facing share, only with consent and a clear university-policy check.

**Outcome:** Less typing, and more sources, without a score and without a tutor account by default.

---

## 10. Out of scope

Do not build these:

- Contribution percentages, rankings, or inactivity.
- Peer ratings, teamwork scores, or grade adjustments.
- A task board, task statuses, assignees, or acceptance criteria.
- A replacement for Jira, Trello, or GitHub Projects.
- Weekly summaries or a standup.
- Chat or video meetings inside GroupProof.
- Screen monitoring, keystrokes, hours, or private messages.
- Reading a diff to judge quality, completion, or who did the work.
- A per-person "nothing recorded" row, or any sort or total that compares how much evidence each person has.
- A required weekly visit. The merge-time question and the single pre-submission sitting are the only prompts.
- A tutor login in the first version.
- An integration with every university system.
- A model that decides who deserves credit.

GroupProof complements the repository and the report. It does not replace either, and it does not replace a peer-assessment system.

---

## 11. Example

A four-person team is building a web application. The course expects a short account of who did what.

1. Alex creates a GroupProof project and invites Minh, Sarah, and James.
2. They connect `campusbite/web`.
3. Minh merges a pull request for the database schema. GitHub sends the event. GroupProof stores "GitHub recorded Minh" and asks who else should be on it. Minh skips. Someone confirms the task label.
4. Sarah's review on the authentication pull request is copied on automatically, so her name is already on that event.
5. Sarah adds the test plan and attaches it to "Write the test plan". Until she does, the unsettled list says the test-plan task has no document. It does not say Sarah has nothing.
6. GitHub closes the continuous-integration issue as Alex. The same "who else" question is open. James says they paired, and Alex adds him. The record still says GitHub recorded Alex, and separately that the team also names James. The statement lists the issue under both names.
7. James has six commits on a branch and a draft pull request. The commits stay detail on the branch. The draft pull request is evidence that the menu work is unfinished, not proof that the feature is done.
8. The night before submission the team goes through the unsettled list once: unanswered names, tasks with no document, links still open. Each person then reads their own section, edits the paragraph, and marks it checked.
9. The team exports Markdown. People stay in name order. Every item still links to GitHub or to the document, with the two authorship sentences on the GitHub items.

The result is a statement they can put in the report. It is not a judgement of what each person is worth.

---

## 12. Success criteria

The first version is useful if a real student team will put the export in their report, and all of these are true:

- Every member could join the project.
- One GitHub repository sent a pull request onto the statement.
- The statement includes at least one item that is not a commit.
- At least one "who else" answer added a person without deleting the GitHub account line.
- A review or `Co-authored-by` trailer was copied on when GitHub already had it.
- The unsettled list a real team sees names tasks and events, and does not name a person as empty.
- Each person can open the original source.
- The team considers the export accurate and fair.
- The export contains no percentage, rank, event total, or grade.

Breaking the assignment into milestones is not a success criterion.

### Validation questions

Ask these before Phase 4.

1. How do you currently explain who did what?
2. Have you disagreed about that, and what was the disagreement about?
3. Where does the evidence live today?
4. What work is hard to show with GitHub alone?
5. Would you open this in week three, or only the night before submission?
6. What would you not want recorded?
7. Would you put this export in the report, or attach it for a tutor?

If the honest answer to question 5 is only the night before, design for that night. Do not add features whose purpose is to make students visit every week.

Do not assume students will use GroupProof because group assignments are unfair. Check whether the statement is easier than the document they already write.

---

## 13. First implementation

Build this slice and stop.

1. Create a project and invite at least two members.
2. Add a task label, "Implement authentication".
3. Connect one GitHub repository.
4. Receive a pull request webhook and store it as evidence. Do not create a timeline row per commit.
5. Show the pull request on the timeline. The unsettled line is "who else should be on this?" or "no task label", not a gap against a person.
6. Link it to the authentication label. If a review or `Co-authored-by` trailer is present, copy that name on and leave the GitHub account line as it was.
7. Add a manual test-plan link on another label. Before it exists, the missing line names that task.
8. On a second GitHub event, answer "who else should be on this?" with another member.
9. Export Markdown in name order, with both authorship sentences, both people on the corrected event, the test plan, and the original URLs.

When that export is reliable, do Phase 2, then put it in front of a real team.

**The statement comes first. Evidence exists so the statement can be traced. AI comes last, and only to draft or suggest, never to decide.**
