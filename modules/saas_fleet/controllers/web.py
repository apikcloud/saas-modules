import json
import logging
import os

import odoo
import psycopg2
from odoo import http
from odoo.addons.web.controllers.main import ensure_db
from odoo.http import request
from odoo.tools import config, str2bool


class HealthCheckFilter(logging.Filter):
    """Prevents health check requests from cluttering the Werkzeug logs."""

    def __init__(self, path, name=""):
        super().__init__(name)
        self.path = path

    def filter(self, record):
        return self.path not in record.getMessage()


logging.getLogger("werkzeug").addFilter(HealthCheckFilter("GET /web/health"))


class HealthController(http.Controller):
    @http.route("/web/health", type="http", auth="none", csrf=False, methods=["GET"])
    def health(self, db_server_status=False, filestore=False, **kw):
        health_info = {"status": "pass"}
        status = 200

        try:
            ensure_db()
        except Exception:
            health_info["status"] = "fail"
            health_info["db"] = False
            status = 500

        if status == 200 and str2bool(str(db_server_status)):
            try:
                with odoo.sql_db.db_connect("postgres").cursor() as cr:
                    cr.execute("SELECT 1")
                health_info["db_server_status"] = True
            except psycopg2.Error:
                health_info["db_server_status"] = False
                health_info["status"] = "fail"
                status = 500

        if status == 200 and str2bool(str(filestore)):
            try:
                fs_ok = self._check_filestore()
                health_info["filestore"] = fs_ok
                if not fs_ok:
                    raise RuntimeError("Filestore not accessible")
            except Exception:
                health_info["filestore"] = False
                health_info["status"] = "fail"
                status = 500

        data = json.dumps(health_info)
        headers = [("Content-Type", "application/json"), ("Cache-Control", "no-store")]
        response = request.make_response(data, headers)
        response.status_code = status
        return response

    def _check_filestore(self):
        """
        Check local FS only. S3 checks have been deliberately omitted:
        the custom S3 storage module is being phased out,
        instances still using it must not enable `filestore=1`.
        """
        data_dir = config.filestore(request.db) if request.db else None
        return bool(
            data_dir
            and os.path.isdir(data_dir)
            and os.access(data_dir, os.R_OK | os.W_OK)
        )
