from test_pip import *
del Desktop, Logic

class Discovery(unittest.TestCase):
    def test_priority(self):
        self.assertEqual(choose_model({}),'')
        self.assertEqual(choose_model({MODEL:2,SMALL:3}),SMALL)
        ms={MODEL:1_900_000_000,'qwen3.6:latest':23_000_000_000,SMALL:3_300_000_000}
        self.assertEqual(choose_model(ms),SMALL)
        self.assertEqual(choose_model(ms,'qwen3.6:latest'),'qwen3.6:latest')
        self.assertEqual(choose_model(ms,'missing'),SMALL)
    def test_skip_cloud(self):
        ms=[{'name':s,'size':123456789} for s in ['llama:cloud','test','bge-embed','abc','text-bert','local']]
        ms[1]['remote_model']='other'
        ms[3]['remote_host']='remote'
        self.assertEqual(local_candidates({'models':ms}),{'local':123456789})
        for info in [{'capabilities':['embedding']},{'remote_host':'remote'}]:
            with self.assertRaises(RuntimeError): check_local(info)
    def test_real_http_sequence(self):
        calls=[]
        class Endpoint(BaseHTTPRequestHandler):
            def log_message(self,*a): pass
            def do_GET(self):
                calls.append((self.path,None))
                self.reply({'models':[{'name':'qwen3.6:latest','size':23000000000}]})
            def do_POST(self):
                payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                calls.append((self.path,payload))
                if self.path=='/api/show': self.reply({'capabilities':['completion','thinking']})
                elif self.path=='/api/chat': self.reply({'message':{'content':'Hello'}})
            def reply(self,obj):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(obj).encode())
        with HTTPServer(('127.0.0.1',0),Endpoint) as srv:
            th=threading.Thread(target=srv.serve_forever,daemon=True)
            th.start()
            try:
                ans=local_reply({'model':'qwen3.6:latest','messages':[]},port=srv.server_port)
                self.assertEqual(ans,'Hello')
                self.assertEqual([r[0] for r in calls],['/api/tags','/api/show','/api/chat'])
                self.assertFalse(calls[-1][1]['think'])
                with self.assertRaises(RuntimeError):
                    local_reply({'model':'missing'},port=srv.server_port)
                self.assertEqual(len(calls),4)
            finally: srv.shutdown(); th.join()
    def test_ui_model_switch_and_failures(self):
        app=ui.QApplication.instance() or ui.QApplication([])
        app.setStyleSheet(ui.STYLE)
        db=Store(':memory:')
        pet=ui.Pet(db)
        p=pet.panel
        def finish():
            for i in range(100):
                if not p.worker: return
                QTest.qWait(15)
            self.fail('UI hung')
        try:
            p.tab(3)
            with patch.object(ui,'scan_models',return_value={}):
                p.scan();finish()
                self.assertEqual(p.result.text(),EMPTY)
                self.assertFalse(p.try_model.isEnabled())
            with patch.object(ui,'scan_models',side_effect=ConnectionRefusedError):
                p.scan();finish()
                self.assertEqual(p.result.text(),OFFLINE)
            with patch.object(ui,'scan_models',return_value={'qwen3.6:latest':23000000000,MODEL:1900000000}),patch.object(ui,'ollama') as mock:
                p.scan();finish()
                self.assertEqual(p.selected,MODEL)
                self.assertTrue(p.ai.isChecked())
                mock.assert_not_called()
                with patch.object(ui,'local_reply',return_value='Ready') as request:
                    p.try_model.click(); finish()
                    self.assertIn('Ready',p.result.text())
                    self.assertEqual(request.call_args.args[0]['model'],MODEL)
                    self.assertNotIn('friend',str(request.call_args.args[0]))
                    p.submit('How do I practise quant?');finish()
                    self.assertEqual(request.call_args.args[0]['model'],MODEL)
                p.picker.setCurrentIndex(p.picker.findData('qwen3.6:latest'))
                with patch.object(ui,'local_reply',side_effect=[RuntimeError('out-of-memory during startup'), 'Smaller reply']) as api:
                    p.submit('Can you brainstorm with me?')
                    finish()
                    self.assertEqual([c.args[0]['model'] for c in api.call_args_list],['qwen3.6:latest',MODEL])
                    self.assertEqual(p.latest,'Smaller reply')
                    self.assertEqual(db.get('chat_model'),MODEL)
                    self.assertFalse(pet.blocked)
                with patch.object(ui,'local_reply',side_effect=RuntimeError('failed to allocate buffer')) as api:
                    p.submit('Give me an idea')
                    finish()
                    self.assertEqual(api.call_count,1)
                    self.assertTrue(pet.blocked)
                    self.assertIn('Not enough free memory',p.latest)
                    p.submit('list everything u can do even your smallest capabilities')
                    self.assertEqual(p.latest,HELP)
                    self.assertEqual(api.call_count,1)
                p.scan();finish()
                self.assertEqual(p.selected,MODEL)
            with patch.object(ui,'scan_models',return_value={SMALL:3300000000}),patch.object(ui,'ollama',return_value='Ready') as api:
                p.download.click();finish()
                self.assertEqual(api.call_args.args[0],'pull')
                self.assertEqual(p.selected,SMALL)
                self.assertFalse(p.download.isEnabled())
        finally:
            pet.tick.stop();pet.clock.stop()
            for w in [p,pet.alert,pet]: w.hide();w.deleteLater()
            QTest.qWait(60)
            db.db.close()
