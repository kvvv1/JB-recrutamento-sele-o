"""Compatibility launcher; the Windows task uses server.py directly."""
import runpy

if __name__ == '__main__':
    runpy.run_module('server', run_name='__main__')
else:
    from app import app, socketio
