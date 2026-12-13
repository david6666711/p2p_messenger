import tempfile
import unittest
from pathlib import Path
import logging
import vortex_logs as vlog

class LoggingTests(unittest.TestCase):
    def test_redact(self):
        vlog.remember_secret("custom-secret-example")
        s=vlog.redact("custom-secret-example sk-or-v1-1234567890123456 Authorization: Bearer abcdef")
        self.assertNotIn("custom-secret-example",s)
        self.assertNotIn("1234567890123456",s)
        self.assertNotIn("abcdef",s)
    def test_formatter(self):
        fmt=vlog.SafeFormatter("%(message)s")
        record=logging.LogRecord("vortex.api",20,"",1,"key=%s",("sk-test-1234567890",),None)
        self.assertNotIn("1234567890",fmt.format(record))
    def test_category(self):
        record=logging.LogRecord("vortex.api",40,"",1,"failed",(),None)
        self.assertTrue(vlog.Category("api").filter(record))
        self.assertTrue(vlog.Category("errors").filter(record))
        self.assertFalse(vlog.Category("media").filter(record))
    def test_rotation_and_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=logging.getLogger("vortex")
            old_dir,old_ready=vlog.LOG_DIR,vlog._ready
            old_handlers=list(root.handlers)
            root.handlers=[]
            try:
                vlog.LOG_DIR=Path(tmp);vlog._ready=False
                vlog.setup()
                vlog.event("api","test event",level=40)
                self.assertIn("test event",(Path(tmp)/"studio.log").read_text(encoding="utf-8"))
                self.assertIn("test event",(Path(tmp)/"api.log").read_text(encoding="utf-8"))
                self.assertIn("test event",(Path(tmp)/"errors.log").read_text(encoding="utf-8"))
                self.assertNotIn("test event",(Path(tmp)/"media.log").read_text(encoding="utf-8"))
                for h in root.handlers:
                    h.maxBytes=100
                vlog.event("api","rotation test %s","x"*120)
                self.assertTrue((Path(tmp)/"studio.log.1").exists())
            finally:
                for h in root.handlers:h.close()
                root.handlers=old_handlers
                vlog.LOG_DIR,vlog._ready=old_dir,old_ready

if __name__=="__main__":
    unittest.main()
