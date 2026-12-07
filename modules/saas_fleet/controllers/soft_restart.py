import hmac
import logging
import os
import signal

from odoo import http
from odoo.addons.web.controllers.main import ensure_db
from odoo.http import request, Response
from odoo.service import server
from odoo.tools import config

_logger = logging.getLogger(__name__)


class SoftRestartController(http.Controller):
    @http.route("/restart", auth="none", type="http", csrf=False, methods=["POST"])
    def saas_restart(self, **kw):
        param_token = request.params.get("fleet_access_token")
        if not param_token:
            return Response("Missing param fleet_access_token", status=400)

        ensure_db()
        conf_token = config.get("fleet_access_token")
        if not conf_token or not hmac.compare_digest(str(conf_token), str(param_token)):
            return Response("Wrong token", status=401)

        _logger.warning("Server restart requested from odoo fleet")
        if getattr(server, "server", None) and hasattr(server.server, "reload"):
            server.server.reload()
        else:
            os.kill(os.getppid(), signal.SIGHUP)

        return Response("OK", status=200)
