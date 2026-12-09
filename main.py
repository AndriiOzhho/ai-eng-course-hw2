"""The corpus of The Link: a RAG system over the historical documents around the 1921 case of the magazine.

    python main.py ingest                       # data/raw -> data/chunks.jsonl, data/documents.csv, data/ingest_report.md
    python main.py search "your question"       # the chunks that answer it (see the options with: search --help)
    python main.py eval-retrieval               # recall@k and MRR of the search -> results/search_metrics.md
    python main.py ask "your question"          # an answer from the documents, with the sources
    python main.py eval --lint                  # check the testset of the answers (the evals themselves: next parts)
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
sys.dont_write_bytecode = True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ingest", help="documents -> chunks")

    measure = commands.add_parser("eval-retrieval", help="measure the search on evals/retrieval_questions.json")
    measure.add_argument("--experiment", choices=["stemming"], help="a separate experiment instead of the main measurement")

    ask = commands.add_parser("ask", help="answer a question from the documents, with the sources")
    ask.add_argument("query")
    ask.add_argument("--as-of", help="a year (Acts in force by it) or \"today\"; by default the year of the question or config.toml")
    ask.add_argument("--config", choices=["vector", "bm25", "hybrid", "hybrid+rerank"], help="the search (default: config.toml)")
    ask.add_argument("--k", type=int, help="how many chunks the search returns")
    ask.add_argument("--budget", type=int, help="tokens of the sources in the prompt")
    ask.add_argument("--show-context", action="store_true", help="list the chunks that went into the prompt")
    ask.add_argument("--no-log", action="store_true", help="do not write output/ask_log.jsonl")

    evals = commands.add_parser("eval", help="evals of the answers on evals/testset.json")
    evals.add_argument("--lint", action="store_true", help="check the testset itself (no model calls)")
    evals.add_argument("--testset", help="another testset file (default: evals/testset.json)")
    evals.add_argument("--calibrate", action="store_true", help="compare the judge with the answers graded by a person")
    evals.add_argument("--judge-prompt", default="judge-v2", help="the judge prompts of prompts/ (default: judge-v2)")
    evals.add_argument("--judge", action="store_true", help="also grade every answer with the judge model (correct, grounded)")
    evals.add_argument("--save-baseline", action="store_true", help="write the numbers of this run to evals/baseline.json")
    evals.add_argument("--gate", action="store_true", help="exit with code 1 if the numbers are worse than evals/baseline.json")
    evals.add_argument("--repeat", type=int, default=1, help="how many times every case is run (default 1)")
    evals.add_argument("--prompt", help="a prompt version of prompts/ (default: config.toml)")
    evals.add_argument("--model", help="another model for this run only, e.g. anthropic/claude-haiku-5.5 (default: config.toml)")
    evals.add_argument("--price-in", type=float, help="USD per 1M input tokens of --model")
    evals.add_argument("--price-out", type=float, help="USD per 1M output tokens of --model")
    evals.add_argument("--no-temperature", action="store_true", help="do not send temperature even if the config sets it")
    evals.add_argument("--no-reasoning", action="store_true", help="switch the reasoning of the model off (OpenRouter `reasoning.enabled = false`)")

    search = commands.add_parser("search", help="find the chunks for a question")
    search.add_argument("query")
    search.add_argument("--config", default="hybrid+rerank",
                        choices=["vector", "bm25", "hybrid", "hybrid+rerank", "bm25+stem", "hybrid+stem", "hybrid+stem+rerank"])
    search.add_argument("--k", type=int, default=5, help="how many results")
    search.add_argument("--doc-type", choices=["law", "debate", "article", "book", "newspaper"])
    search.add_argument("--source", help="legislation, hansard, tna, parliament, wikipedia, gutenberg, trove")
    search.add_argument("--version", choices=["original", "enacted", "latest"], help="version of an Act")
    search.add_argument("--as-of", type=int, help="a year: Acts that came into force later are left out")
    search.add_argument("--group", action="append", default=["public"], help="access group (repeat for several)")
    search.add_argument("--fixed", action="store_true", help="search the fixed-window chunks (for the comparison)")

    args = parser.parse_args()
    if args.command == "ingest":
        from build import run
        return run()
    if args.command == "ask":
        from answer import run
        return run(args)
    if args.command == "eval":
        from evals import run
        return run(args)
    if args.command == "eval-retrieval":
        from retrieval_eval import run, run_stemming
        return run_stemming() if args.experiment == "stemming" else run(args)
    from search import run
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
