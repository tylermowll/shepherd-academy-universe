# The Necklace reading rehearsal

Sign in as a learner and open **Practice**. Choose **Read and discuss a text**,
enter a topic such as “Character, evidence and irony in The Necklace,” then use
**Paste a text** with [the excerpt](the-necklace-excerpt.txt). It contains
5,347 characters plus a trailing newline, within the 50,000-character limit.

Open **Adjust questions and guidance** to choose **Read in sections** for
guided practice or **Use the whole text** if you have already read it.
Choose **Start learning** to generate a question. In guided mode,
**Next activity** and the easier or harder choices under **Next activity options**
reuse the current section. **Previous section** and **Next section** move
through the saved text independently of question difficulty. To change modes
during practice, open **Reading pace** and choose **Apply reading pace**.

This is a continuous excerpt from Guy de Maupassant's _The Necklace_, beginning
“At the end of a week they had lost all hope” and ending with Mme. Forestier's
revelation. It includes the replacement purchase, repayment, and ending, but
omits the opening and ball. It is not an abridgment or an AI-written retelling.
Only whitespace was normalized. It contains the ending of the story.

Source: [Project Gutenberg eBook 12758](https://www.gutenberg.org/ebooks/12758),
_Library of the World's Best Mystery and Detective Stories_, edited by Julian
Hawthorne. The catalog identifies the edition as public domain in the USA;
the text does not identify the English translator. Downloaded 2026-10-08 from
<https://www.gutenberg.org/ebooks/12758.txt.utf-8>. Exact source-file SHA256 and
attribution are recorded in [the fixture](reading-necklace-v1.json).
The public-domain story is separate from this repository's original synthetic
questions, responses, follow-ups, and review criteria.

The fixture exercises three cases, each with initial feedback, a follow-up,
and a new question: correct literal understanding, a mistaken comparison of
the two necklaces, and a supported alternative interpretation of Mathilde.
Review notes stay out of model prompts. They are evaluator criteria, not
learner-facing answer keys or a model grading rubric.

Check the expected response formats with the mock provider:

```sh
UV_NO_ENV_FILE=1 uv run --locked --no-env-file \
  python -m math_tutor.reading_evaluation \
  --fixtures evals/fixtures/reading-necklace-v1.json \
  --output /tmp/shepherd-necklace-mock.json
```

This command does not call a real model or establish tutoring quality. Follow
[TUTOR_EVALUATION](../../docs/TUTOR_EVALUATION.md) for live authorization, budgets
and human review. Historical Muse CLI reports record tests of the prompts;
they do not test the web app's configured provider or worker.
