# Blind tests

Synthetic lab reports with planted mistakes, written without access to the code. Every name in them is fictional. Each set was checked in three rounds before anyone looked at a result: by LabLint, and by the same model on its own. After that its misses were used to improve LabLint, so a set gives an honest number only once. The version online today does better on the older sets than this table says.

A few experiments, such as the venturi meter, appear in two sets with other data and another layout. The reports themselves were new each time.

## Results

Model for both: `qwen4-35b-a3b` on Adaption, reasoning off, the same report text. The three numbers in a cell are the three rounds.

| Set | Reports | Mistakes found: LabLint | Mistakes found: model alone | Right numbers called wrong: LabLint | Right numbers called wrong: model alone |
|---|---|---|---|---|---|
| 1 (22 December) | 12 | 9, 8, 8 of 12 | 7, 7, 5 of 12 | 0, 6, 1 | 24, 17, 14 |
| 2 (22 December) | 12 | 8, 9, 8 of 12 | 9, 10, 7 of 12 | 7, 9, 7 | 8, 18, 19 |
| 3 (23 December) | 12 | 4, 4, 5 of 12 | 7, 9, 8 of 12 | 0, 0, 0 | 3, 10, 4 |
| 4 (24 December) | 14 | 11, 10, 10 of 14 | 11, 10, 10 of 14 | 5, 1, 0 | 13, 4, 15 |
| 5 (24 December) | 14 | 8, 8, 7 of 14 | 8, 7, 8 of 14 | 3, 3, 2 | 16, 14, 5 |
| 6 (24 December) | 14 | 10, 6, 9 of 14 | 5, 6, 7 of 14 | 1, 0, 1 | 4, 18, 10 |

Some reports have no mistake at all. How many of them were still told that a number is wrong:

| Set | Reports without a mistake | LabLint | Model alone |
|---|---|---|---|
| 1 | 4 | 0, 2, 0 | 3, 4, 3 |
| 2 | 4 | 3, 3, 3 | 3, 4, 4 |
| 3 | 4 | 0, 0, 0 | 0, 2, 1 |
| 4 | 5 | 1, 0, 0 | 1, 2, 2 |
| 5 | 5 | 1, 2, 2 | 2, 2, 2 |
| 6 | 5 | 1, 0, 1 | 1, 4, 1 |

Set 3 showed the largest gap. LabLint recomputed what the student had written, so a wrong formula that was worked out neatly passed the check. Since then the model is also asked which formula belongs to a result, and a number it doubts is hidden and has to be worked out again before LabLint reports it.

## How it was scored

The same rules for both, applied by reading every answer:

- **Found:** the planted number is named as wrong. It still counts when the correction is wrong too, unless the correction shows that the mistake itself was overlooked (a sum of 373.80 instead of 273.80, "corrected" to 373.76).
- **Right number called wrong:** a right number is given another value. One entry counts once, also when it lists several numbers.
- **Not counted:** an entry that the same answer takes back, a difference only in the number of digits, a number that is wrong because of a planted mistake, and advice without another value.

## Files

Each `set-N/` holds the reports as `.docx` and three files:

- `truth.json`: the planted mistakes in words (`planted`), the numbers written and the right ones (`wrong`), and numbers that are wrong only because of them (`follow_on`).
- `lablint.json`: what LabLint reported in each of the three rounds, per report.
- `chat.json`: the answers of the model alone in each round. Text instead of a list means that the answer was not valid JSON; it was read and scored all the same.

To try one, open a report at [lablint.vercel.app/check](https://lablint.vercel.app/check) with the general physics lab and compare the result with `truth.json`.

## The question for the model alone

```text
You are checking a student's lab report. Recompute every number you can from the data in the report: means, standard deviations, standard errors, derived quantities, propagated uncertainties, percent errors, fits, rounding and the conclusion. List every mistake. If there is none, return an empty list.

Answer with JSON only: {"mistakes": [{"quantity": "...", "reported": "...", "correct": "...", "reason": "..."}]}

REPORT:
(the text of the report, tables as rows with |)
```

## Limits

The reports are synthetic and the scoring was done by the people who built LabLint. One model, DOCX only, 14 reports at most in a set: a difference of one or two mistakes means nothing.
