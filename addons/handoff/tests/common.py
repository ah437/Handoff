import base64

from odoo.tests import TransactionCase

from .messy_files import TODAY, make


class MoveCase(TransactionCase):
    seed, customers = 7, 40

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.files, cls.truth, cls.planted = make(cls.seed, cls.customers)
        cls.user = cls.env["res.users"].create({"name": "Sam Consultant", "login": "sam", "group_ids": [(6, 0, [cls.env.ref("handoff.group_user").id])]})
        cls.lead = cls.env["res.users"].create({"name": "Lee Lead", "login": "lee", "group_ids": [(6, 0, [cls.env.ref("handoff.group_manager").id])]})

    def start(self, files=None):
        project = self.env["handoff.project"].with_user(self.user).create({"name": "Brightwater", "go_live_date": TODAY})
        for name, raw in (files or self.files).items():
            project.add_file(name, base64.b64encode(raw).decode())
        project.action_check()
        return project

    def answer_all(self, project):
        for _ in range(6):
            todo = project.question_ids.filtered(lambda q: not q.answered)
            if not todo:
                return project
            for q in todo:
                answer = next((a for _kind, key, a in self.planted if q.key == key or q.key.startswith(key + ":")), None)
                self.assertIsNotNone(answer, f"Unexpected question: {q.key}")
                q._answer(answer, "Dana")
            project.action_check()
        self.fail("Questions never ended")

    def until(self, project, free):
        """Answer the other questions until one of this kind comes up. Some only appear once earlier ones are settled."""
        while not (found := project.question_ids.filtered(lambda q: q.free == free and not q.answered)):
            q = project.question_ids.filtered(lambda q: not q.answered)[0]
            q._answer(next(a for _k, key, a in self.planted if q.key == key or q.key.startswith(key + ":")), "Dana")
            project.action_check()
        return found[0]

    def ready(self):
        project = self.answer_all(self.start())
        run = project.action_rehearse()
        self.assertTrue(run.passed, run.check_ids.filtered(lambda c: not c.passed).mapped("name"))
        project._approve("Dana Okafor")
        return project

    def live(self):
        project = self.ready()
        project.with_user(self.lead).action_go_live()
        return project

    def moved(self, project, entity, key):
        link = project.link_ids.filtered(lambda l: l.entity == entity and l.key == key)
        return self.env[link.res_model].browse(link.res_id) if link else self.env["maintenance.equipment"]

    def rewrite(self, name_part, old, new, encoding="utf-8"):
        """A newer version of one file, with some text replaced."""
        name = next(n for n in self.files if name_part in n)
        text = self.files[name].decode(encoding)
        self.assertIn(old, text)
        return name, base64.b64encode(text.replace(old, new).encode(encoding)).decode()
