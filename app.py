"""Flask web application for the GitHub Repository Analyzer."""

import logging
import os

from dotenv import load_dotenv
from flask import Flask, render_template, request

load_dotenv()

from config import CACHE_ENABLED, CACHE_TTL_SECONDS, DATABASE_PATH, SECRET_KEY
from database import get_cached_analysis, set_cached_analysis
from github_analyzer import GitHubAnalyzer, GitHubAPIError, RepositoryInputError

logging.basicConfig(level=logging.INFO)


def create_app(analyzer=None):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = SECRET_KEY
    app.config["DATABASE_PATH"] = DATABASE_PATH
    app.config["CACHE_ENABLED"] = CACHE_ENABLED
    app.config["CACHE_TTL_SECONDS"] = CACHE_TTL_SECONDS
    repository_analyzer = analyzer or GitHubAnalyzer()

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.post("/analyze")
    def analyze():
        repository_input = request.form.get("repository", "")
        try:
            owner, repository = repository_analyzer.parse_repository_input(repository_input)
            cache_key = "{}/{}".format(owner.lower(), repository.lower())
            result = None
            if app.config["CACHE_ENABLED"]:
                result = get_cached_analysis(
                    cache_key,
                    app.config["DATABASE_PATH"],
                    app.config["CACHE_TTL_SECONDS"],
                )
            if result is None:
                result = repository_analyzer.analyze("{}/{}".format(owner, repository))
                if app.config["CACHE_ENABLED"]:
                    set_cached_analysis(
                        cache_key,
                        result,
                        app.config["DATABASE_PATH"],
                    )
            return render_template("result.html", result=result)
        except RepositoryInputError as error:
            return render_template("index.html", error=str(error), repository=repository_input), 400
        except GitHubAPIError as error:
            return render_template("index.html", error=error.user_message), error.status_code

    @app.route("/compare", methods=["GET", "POST"])
    def compare():
        if request.method == "GET":
            return render_template("compare.html", repositories=["", ""])

        inputs = [value.strip() for value in request.form.getlist("repositories") if value.strip()]
        if not 2 <= len(inputs) <= 5:
            return render_template(
                "compare.html",
                repositories=inputs or ["", ""],
                error="Enter between 2 and 5 repository names or GitHub URLs.",
            ), 400

        results = []
        seen = set()
        repositories_to_analyze = []
        try:
            for repository_input in inputs:
                owner, repository = repository_analyzer.parse_repository_input(repository_input)
                key = "{}/{}".format(owner.lower(), repository.lower())
                if key in seen:
                    return render_template(
                        "compare.html",
                        repositories=inputs,
                        error="Each repository must be different.",
                    ), 400
                seen.add(key)
                repositories_to_analyze.append("{}/{}".format(owner, repository))
        except RepositoryInputError as error:
            return render_template("compare.html", repositories=inputs, error=str(error)), 400

        try:
            for repository_name in repositories_to_analyze:
                results.append(repository_analyzer.analyze(repository_name))
        except GitHubAPIError as error:
            return render_template(
                "compare.html",
                repositories=inputs,
                error=error.user_message,
            ), error.status_code

        return render_template("compare.html", repositories=inputs, results=results)

    @app.get("/about")
    def about():
        return render_template("about.html")

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host=os.getenv("FLASK_HOST", "127.0.0.1"),
        port=int(os.getenv("FLASK_PORT", "5065")),
        debug=os.getenv("FLASK_DEBUG", "false").lower() == "true",
    )
