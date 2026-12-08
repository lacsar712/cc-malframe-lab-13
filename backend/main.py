# -*- coding: utf-8 -*-
from __future__ import annotations
import os
from flask import Flask, Response, redirect, request
from waitress import serve
from http_core import boot, handle

PORT = int(os.environ.get("MALFRAME_PORT") or "15000")


def create_app() -> Flask:
    boot()
    app = Flask(__name__, static_folder=None)

    @app.route("/", defaults={"path": ""}, methods=["GET", "POST"])
    @app.route("/<path:path>", methods=["GET", "POST"])
    def all_routes(path: str):
        full = "/" + path
        if request.query_string:
            full += "?" + request.query_string.decode()
        body = None
        if request.method == "POST":
            body = request.get_json(silent=True) or {}
        cookies = {k: v for k, v in request.cookies.items()}
        headers = {k: v for k, v in request.headers.items()}
        st, b, ct, set_c, del_c, redir = handle(request.method, full, body, cookies, headers)
        if redir:
            return redirect(redir)
        resp = Response(b, status=st, content_type=ct)
        if set_c:
            resp.set_cookie(set_c[0], set_c[1], httponly=True, path="/", max_age=12 * 3600)
        if del_c:
            resp.delete_cookie(del_c, path="/")
        return resp

    return app


def main() -> None:
    app = create_app()
    serve(app, host="0.0.0.0", port=PORT, threads=8)


if __name__ == "__main__":
    main()
