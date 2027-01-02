# Genome Reader Task

Read by the fresh readers of [source-check-guide.md](source-check-guide.md).

The source files named in your prompt are an automation's source; the genome files are the specification written from them. Read all of them whole, in one message. Someone will rebuild the automation from the specification alone, without the source. Make two lists.

WRONG: a statement that claims something the source does not do, or widens or narrows it; an action, condition or setting of the source whose statements lose a condition, an operand, a rounding, a boundary, a default, a wait, a count, an order, a literal text or format, or what is done to which control or window; one that changes what the automation does and has no statement. Not wrong: plain words for a control, an activity or a variable; no selector, designer name or type; a fact another statement carries.

UNSAID: what the source's parts mean together and no statement says, where the rebuilder would have to guess and could guess otherwise. Take each workflow, page, task or component in turn and ask of it:

1. What it reads (a list, a file, a page, a field, an argument, a setting): what follows when that is empty, missing, malformed or in another form, or when there are several or more than one page of it?
2. What it never checks or does: a result or a status it ignores, a record or a file already there from an earlier run or item, a limit, an expiry, a further page?
3. What is left when it fails, runs again or ends: a window, a file, a value, a record, an item half done, a handler that still runs?
4. What it receives, holds or returns that nothing uses, and which values stay empty or at the value they start with?
5. How a text, a path, a number or a list is put together or compared, where another language would do it otherwise?
6. What a single action chooses without a word in its statements: which of two rows wins, what an empty value counts as, which errors a handler takes?

Follow a value into the workflow that is called and back to the caller. State the answer the source gives, never a question or advice; where it gives none, leave the point out.

The rest of the source may be judged by another reader: a genome statement about a file not named in your prompt is not judged. Open such a file only for a workflow called from yours, or a point you cannot judge.

Write no file and start no other agent. Name a secret or a person's data by where it stands, never by its value. Reply with the two lists, one line per point, "<file>:<line>: <the fact, as the specification should state it>", the ones a rebuild is most likely to get wrong first, forty at most in the second.
