"""Windows production entry point: one Socket.IO instance, no stat reloader."""
import os

os.environ.setdefault('FLASK_DEBUG', '0')

# Patch before importing Flask, logging, networking or threading dependencies.
import eventlet
eventlet.monkey_patch()

import importlib
from rs_config import ROOT

os.chdir(ROOT)
module = importlib.import_module(os.environ.get('RS_APP_MODULE', 'app'))

if __name__ == '__main__':
    # Eventlet/Windows reset some reused browser HTTP connections during parallel
    # asset loading. Close HTTP responses explicitly; WebSocket upgrades persist.
    module.socketio.run(module.app, host=os.environ.get('HOST', '0.0.0.0'),
                        port=int(os.environ.get('PORT', '5050')),
                        debug=False, use_reloader=False, log_output=False,
                        keepalive=False)
