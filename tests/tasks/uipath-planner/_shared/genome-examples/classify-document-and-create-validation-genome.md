<!-- UIPATH-AUTOMATION-GENOME: component | This file is the specification of a UiPath automation: what it does first, then how it is set up and built.
     To build it, or to change the finished automation, invoke the uipath-genome skill. To change this file, invoke the uipath-planner skill.
     Do NOT execute these steps directly, and do NOT start from a skill it names. -->

# Genome: Classify Document and Create Validation

> Classify documents using a generative AI classifier and route low-confidence results to human reviewers via Action Center.

> **This is a UiPath automation blueprint.** Do not execute these steps directly. Build it with the **uipath-genome** skill.

| Status | |
|---|---|
| Written from | the request to classify documents and have a person check the uncertain ones |
| Approved | not yet |
| Built | not yet |
| Deployed | nowhere |
| Lists | written by the build |

## Overview

This automation classifies documents using Document Understanding's generative classifier against a configurable set of document types. Each document type is matched using a natural-language prompt, and the classifier returns the best-matching type along with a confidence score.

When the classification confidence falls below a configurable threshold, the automation creates a validation task in Action Center, suspends execution, and waits for a human reviewer to confirm or correct the classification. High-confidence classifications are accepted automatically. Orchestrator persistence keeps the process state while suspended, and execution resumes when the reviewer completes the task. A document is done when its type is accepted, confirmed or corrected; when the classifier stays unavailable, its job fails.

| Before | During | After |
|---|---|---|
| the caller passes the path of one document *[Inferred: D1]* | a reviewer confirms or corrects the type of each low-confidence document in Action Center | the caller takes the type, the confidence and whether a person validated it |

## Workflow

**Steps:** in full

1. **Receive document** (input: file path; output: document reference):
   a. Accept the document path as an input argument
   b. Load the document from the local file system
2. **Classify document** (input: document reference; output: document type and confidence 0-100%):
   a. Submit the document to the generative classifier
   b. Evaluate it against each configured document type using that type's natural-language prompt (e.g. "Is this an Invoice?")
   c. Return the best-matching type and its confidence; results under the minimum confidence are not returned
3. **Evaluate confidence** (input: type and confidence; output: routing decision):
   a. If confidence is at or above the validation threshold, accept the result — no human review
   b. Otherwise continue to human validation
4. **Create validation task** (input: low-confidence result; output: Action Center task):
   a. Create a classification validation task titled with the document file name
   b. Attach the classifier's suggested type so the reviewer sees it
   c. Route the task to the configured folder and store the document in the configured bucket
   d. Set the configured priority
   e. Log document type and confidence for audit
5. **Wait for validation** (input: task; output: validated type):
   a. Suspend the process; Orchestrator persistence holds the state
   b. Resume when the reviewer completes the task
   c. Read the reviewer's confirmed or corrected type

## Business Rules

### Step 3: Evaluate confidence
- If classification confidence is below the threshold (default 70%), route to human validation; otherwise accept without review. (BR-01)

### General
- One natural-language prompt per document type; adding or removing a type does not affect the others. (BR-02)

## Messages, Files and Reports

- **Validation task:** one per low-confidence document, in the folder of Configuration Question 5: the document's file name as its title, the document and the suggested type.
- **Log:** document type and confidence before the run suspends; the document path and the error of an unhandled exception.

## Error Handling

| What goes wrong | The item | The run | Who acts | What the next run finds |
|---|---|---|---|---|
| Classifier unavailable or timed out (step 2) | retried once, then failed with the error message in the job log | the job fails | the caller | the document as it was |
| Platform interruption while suspended (step 5) | keeps waiting: persistence restores the wait | goes on, no state is lost | nobody | the open task |
| Unhandled exception (any step) | failed | logs the document path and error, and the job is marked faulted | the caller | the document as it was |

## Acceptance Criteria

1. Given a document file, the automation returns a document type from the configured set with a confidence score.
2. Given a classification at or above the threshold, no validation task is created and the result is returned as final.
3. Given a classification below the threshold, a validation task appears in Action Center with the document name and the suggested type.
4. Given a validation task is created, the process suspends and resumes only after the reviewer completes it.
5. Given a low-confidence classification, the job log contains the document type and confidence before suspension.
6. Given a completed validation task, the automation returns the reviewer's confirmed or corrected type with `ValidatedByHuman` true.
7. Given the classifier is unavailable twice in a row, the job fails with the classifier error in the log.

## Open Decisions

1. How is the main workflow started? (reading; answered by: whoever knows the process; reading: another automation or a person calls it with a document path, since it has no trigger of its own and none is described) — Interface

## Components

| # | Component | Type | Skill | Steps | Notes |
|---|---|---|---|---|---|
| 1 | Classify Document and Create Validation | RPA process | `uipath-rpa` | 1–5 | Steps 1–2: the Document Understanding generative classifier is an activity-based XAML workflow. Steps 3–5: conditional logic plus Action Center create/wait activities with process persistence in XAML; an RPA process authors its own validation gate |

## Target Applications

| Application | Reached by | Notes |
|---|---|---|
| Document Understanding | its generative classifier | Document classification with per-type natural-language prompts |
| Action Center | its create and wait activities | Human-in-the-loop validation: tasks for low-confidence classifications |
| Orchestrator | the robot's connection | Process persistence, storage bucket for documents, folder for Action Center task routing |

## Platform Dependencies

### Storage buckets

| Bucket | Holds | Written by | Read by |
|--------|-------|------------|---------|
| du_storage_bucket (Configuration Question 4) | the document while its validation task is open | step 4 | the validation task, step 5 |

### Action Center

| Resource | Used by | Purpose |
|----------|---------|---------|
| Validation task, in the folder of Configuration Question 5 | steps 4–5 | the reviewer confirms or corrects a low-confidence document type |

## Configuration Questions

1. Which document types should the classifier recognise? (constant; default: Receipt, Invoice, W-9, Certificate of Filing, Form 1040)
2. What minimum confidence must the classifier reach to return a result at all? (constant; default: 50%)
3. What confidence threshold triggers human validation? (constant; default: 70%)
4. Which Orchestrator storage bucket holds documents during validation? (setting; default: du_storage_bucket)
5. Which Orchestrator folder receives the Action Center tasks? (setting; default: the process's own folder)
6. What task priority for validation tasks? (constant; default: Medium)

## Transactional Shape

Not transactional: one item's work started per item by the caller that passes the document path; a caller that iterates over documents is the candidate consumer and carries the shape.

## Interface

- **Inputs:** `DocumentPath` (string) — path to the document file to classify; the main workflow has no trigger of its own: another automation or a person calls it *[Inferred: D1]*
- **Outputs:** `DocumentType` (string), `Confidence` (number 0-100), `ValidatedByHuman` (boolean)
- **Side effects:** an Action Center task when confidence is below the threshold; the document uploaded to the storage bucket

## Deployment

- **Packaging and route:** one package
- **Entry points:** the main workflow, started with `DocumentPath`
- **Runtime:** Windows, unattended, with persistence while a task is open
- **Kept out of the logs:** none

## Record of the Build

Not built yet.
