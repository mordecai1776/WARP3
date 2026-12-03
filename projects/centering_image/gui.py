# WARP3/projects/centering_image/gui.py
# Used by: run_gui.pyw, python gui.py, tests/test_monitor.py.
# Uses: monitor.py, tkinter; optional Pillow for resized image previews.
# Description: Native live observer of image attempts, reader evidence, research and training.
# User intention: Give the project a normal GUI that tells the user what it is doing.
# User intention (2026-09-08): the research side of the generation system belongs in this
# window too — what research read, which concepts it grounded, and why the next subject was
# chosen. And an image is shown only when every reader recognised it at 100%; when it is
# withheld the run's reason appears where the image would have been.
from __future__ import annotations

import argparse
import json
import os
import queue
import threading
import tkinter as tk
from tkinter import ttk
from pathlib import Path

from monitor import PROJECT, STATE, STAGES, image_path, read_snapshot
from readers import fully_recognised

BG, PANEL, FG, DIM, ACCENT = '#10161e', '#19232f', '#edf2f7', '#a6b4c5', '#65dcc0'


class Observer:
    """Keep disk reads in a worker and all window updates on Tk's main thread."""

    def __init__(self, root, state=STATE):
        self.root, self.state = root, Path(state)
        self.closed = threading.Event()
        self.wake = threading.Event()
        self.results = queue.Queue(maxsize=1)
        self.selected = None
        self.snapshot = None
        self.picture = None
        self.last_render = None
        self.launched = None
        self.space_records = []
        self.space_selected = None
        self.space_image_selected = None
        root.title('CENTERING IMAGE — Experiment observer')
        root.geometry('1180x850')
        root.minsize(940, 720)
        root.configure(bg=BG)
        root.protocol('WM_DELETE_WINDOW', self.close)
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('.', background=BG, foreground=FG, font=('Segoe UI', 10))
        style.configure('TFrame', background=BG)
        style.configure('TButton', padding=(12, 7))
        style.configure('TEntry', fieldbackground=PANEL, foreground=FG, insertcolor=FG)
        root.option_add('*TCombobox*Listbox.background', PANEL)
        root.option_add('*TCombobox*Listbox.foreground', FG)
        style.configure('TNotebook.Tab', padding=(18, 9))
        style.map('TNotebook.Tab', background=[('selected', PANEL)])
        style.map('TCombobox', fieldbackground=[('readonly', PANEL)],
                  foreground=[('readonly', FG)], selectbackground=[('readonly', PANEL)],
                  selectforeground=[('readonly', FG)])
        style.configure('Treeview', background=PANEL, fieldbackground=PANEL,
                        foreground=FG, rowheight=31)
        style.map('Treeview', background=[('selected', '#31536a')])
        style.configure('Treeview.Heading', background=PANEL, foreground=FG)
        shell = ttk.Frame(root, padding=22)
        shell.pack(fill='both', expand=True)
        top = ttk.Frame(shell)
        top.pack(fill='x')
        self.label(top, 'CENTERING / IMAGE', 21, ACCENT).pack(side='left')
        ttk.Button(top, text='Project notes', command=self.notes).pack(side='right')
        self.label(shell, 'Experiment observer · Eye model structure', 10, DIM).pack(anchor='w', pady=(2, 16))
        controls = ttk.Frame(shell)
        controls.pack(fill='x')
        self.label(controls, 'Run', 10, DIM).pack(side='left', padx=(0, 10))
        self.run = tk.StringVar(value='Latest run')
        self.chooser = ttk.Combobox(controls, textvariable=self.run, state='readonly', width=36,
                                    values=['Latest run'])
        self.chooser.pack(side='left')
        self.chooser.bind('<<ComboboxSelected>>', self.choose)
        ttk.Button(controls, text='Refresh', command=self.wake.set).pack(side='left', padx=8)
        ttk.Button(controls, text='Start training', command=self.start_dialog).pack(side='left')
        self.pause_button = ttk.Button(controls, text='Pause', command=lambda:self.command('pause'), state='disabled')
        self.pause_button.pack(side='left', padx=5)
        self.stop_button = ttk.Button(controls, text='Stop', command=lambda:self.command('stop'), state='disabled')
        self.stop_button.pack(side='left')
        self.files = ttk.Button(controls, text='Open run files', command=self.open_files, state='disabled')
        self.files.pack(side='right')
        self.health = self.label(shell, 'CONNECTING TO PROJECT STATE', 11, ACCENT)
        self.health.pack(anchor='w', pady=(18, 4))
        self.notice = self.label(shell, 'Reading experiment status…', 11)
        self.notice.configure(wraplength=1000)
        self.notice.pack(anchor='w')
        self.target = self.label(shell, 'Trying to generate: waiting for a subject', 14, ACCENT)
        self.target.configure(wraplength=850)
        self.target.pack(anchor='w', pady=(8, 0))
        self.target.bind('<Configure>', lambda e: self.target.configure(
            wraplength=max(400, root.winfo_width()-70)))
        root.bind('<Configure>', lambda e: self.notice.configure(wraplength=max(400, root.winfo_width()-60)) if e.widget == root else None)
        self.stages = ttk.Frame(shell)
        self.stages.pack(fill='x', pady=16)
        self.stage_labels = []
        for i, name in enumerate(STAGES):
            item = self.label(self.stages, f'{i+1}  {name.title()}', 10, DIM)
            item.pack(side='left', expand=True, fill='x')
            self.stage_labels.append(item)
        self.footer = self.label(shell, f'Watching {self.state}', 9, DIM)
        self.footer.pack(side='bottom', anchor='w', pady=(12, 0))
        self.book = ttk.Notebook(shell)
        self.book.pack(fill='both', expand=True)
        overview = ttk.Frame(self.book, padding=16)
        self.book.add(overview, text='Overview')
        overview.columnconfigure(0, weight=3)
        overview.columnconfigure(1, weight=2)
        overview.rowconfigure(1, weight=1)
        self.task = self.label(overview, 'No task submitted', 13)
        self.task.configure(wraplength=850)
        self.task.grid(row=0, column=0, columnspan=2, sticky='w', pady=(0, 12))
        self.preview = tk.Canvas(overview, bg=PANEL, highlightthickness=0, width=400, height=260)
        self.preview.grid(row=1, column=0, sticky='nsew', padx=(0, 20))
        self.preview.bind('<Configure>', lambda _e: self.draw_image())
        side = ttk.Frame(overview)
        side.grid(row=1, column=1, sticky='nsew')
        self.values = {}
        for name in ('Attempt', 'Reader acceptance', 'Independent accuracy', 'Checkpoint'):
            self.label(side, name.upper(), 9, DIM).pack(anchor='w', pady=(5, 3))
            self.values[name] = self.label(side, 'Not recorded', 14)
            self.values[name].configure(wraplength=300)
            self.values[name].pack(anchor='w', pady=(0, 6))
        self.label(side, 'ACCURACY OVER ATTEMPTS', 9, DIM).pack(anchor='w', pady=(8, 0))
        self.label(side, 'Mint: readers   ·   Blue: independent evaluation', 9, DIM).pack(side='bottom', anchor='w')
        self.chart = tk.Canvas(side, height=110, bg=PANEL, highlightthickness=0)
        self.chart.pack(fill='both', expand=True, pady=(8, 3))
        self.chart.bind('<Configure>', lambda _e: self.draw_chart())
        readers = ttk.Frame(self.book, padding=12)
        self.book.add(readers, text='Reader evidence')
        self.reader_tree = self.table(readers, ('Reader', 'Observation', 'Difference / evidence'), (170, 380, 380))
        self.reader_tree.bind('<<TreeviewSelect>>', self.show_reader)
        self.reader_detail = self.textbox(readers, 6)
        self.write(self.reader_detail, 'Select a reader to inspect its complete recorded response.')
        activity = ttk.Frame(self.book, padding=12)
        self.book.add(activity, text='Activity')
        self.activity = self.textbox(activity, 18, expand=True)
        training = ttk.Frame(self.book, padding=12)
        self.book.add(training, text='Training block')
        self.training_status = self.label(training, 'No training updates yet', 11, ACCENT)
        self.training_status.pack(anchor='w', pady=(0, 8))
        self.block_tree = self.table(training, ('Tag', 'Kind', 'Last loss', 'Weight share', 'Training mass', 'Loss reduction / mass'), (170, 95, 110, 110, 140, 180))
        self.outcome_text = self.textbox(training, 5)
        reference = ttk.Frame(self.book, padding=12)
        self.book.add(reference, text='Online reference')
        self.label(reference, 'Search results are checked by the readers before entering training.', 10, DIM).pack(anchor='w', pady=(0, 10))
        self.reference_preview = tk.Canvas(reference, bg=PANEL, highlightthickness=0, width=400, height=250)
        self.reference_preview.pack(fill='both', expand=True)
        self.reference_preview.bind('<Configure>', lambda _e:self.draw_reference())
        self.build_research()
        self.build_spaces()
        standards = ttk.Frame(self.book, padding=12)
        self.book.add(standards, text='Standards & reviews')
        self.standard_text = self.textbox(standards, 8)
        self.review_tree = self.table(standards, ('Subject', 'Status', 'Passed standard', 'Reviews', 'Next review by'), (230, 160, 120, 100, 200))
        threading.Thread(target=self.poll, daemon=True, name='centering-observer').start()
        self.timer = root.after(100, self.receive)

    def label(self, parent, text, size=10, color=FG):
        """Shared typography for a readable native window."""
        return tk.Label(parent, text=text, bg=BG, fg=color, font=('Segoe UI', size), anchor='w', justify='left')

    def table(self, parent, columns, widths):
        """Scrollable rows retain access to evidence beyond the visible area."""
        frame = ttk.Frame(parent)
        frame.pack(fill='both', expand=True)
        tree = ttk.Treeview(frame, columns=columns, show='headings', height=8)
        for name, width in zip(columns, widths):
            tree.heading(name, text=name)
            tree.column(name, width=width, minwidth=100)
        bar = ttk.Scrollbar(frame, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=bar.set)
        bar.pack(side='right', fill='y')
        tree.pack(fill='both', expand=True)
        return tree

    def textbox(self, parent, height, expand=False):
        """Selectable, scrollable evidence text stays read-only."""
        frame = ttk.Frame(parent)
        frame.pack(fill='both', expand=expand, pady=(8, 0))
        box = tk.Text(frame, height=height, bg=PANEL, fg=FG, wrap='word',
                      relief='flat', padx=12, pady=12, font=('Consolas', 10))
        bar = ttk.Scrollbar(frame, command=box.yview)
        box.configure(yscrollcommand=bar.set)
        bar.pack(side='right', fill='y')
        box.pack(fill='both', expand=True)
        return box

    def write(self, box, text):
        """Replace observer text without allowing edits to evidence."""
        box.configure(state='normal')
        box.delete('1.0', 'end')
        box.insert('1.0', text)
        box.configure(state='disabled')

    def choose(self, _event=None):
        """Pin a historical run or follow the latest published run."""
        self.selected = None if self.run.get() == 'Latest run' else self.run.get()
        self.wake.set()

    def poll(self):
        """Disk latency must never freeze the window or prevent closing it."""
        while not self.closed.is_set():
            selected = self.selected
            try:
                result = read_snapshot(self.state, selected)
                from spaces import list_spaces
                result['spaces']=list_spaces(self.state)
            except Exception as exc:
                result = {'runs': [], 'data': None, 'run_dir': None,
                          'health': 'error', 'notice': f'Status unavailable: {exc}'}
            if self.results.full():
                try:
                    self.results.get_nowait()
                except queue.Empty:
                    pass
            self.results.put((selected, result))
            self.wake.wait(1)
            self.wake.clear()

    def receive(self):
        """Ignore reads from an old selection; render new state on the UI thread."""
        try:
            selected, result = self.results.get_nowait()
            if selected == self.selected:
                self.render(result)
        except queue.Empty:
            pass
        except Exception as exc:
            self.health.configure(text='DISPLAY ERROR', fg='#ffb88c')
            self.notice.configure(text=str(exc))
        if not self.closed.is_set():
            self.timer = self.root.after(150, self.receive)

    def render(self, view):
        """Missing measurements stay missing, never manufactured as zero scores."""
        self.snapshot = view
        self.refresh_spaces(view.get('spaces',[]))
        data = view['data'] or {}
        self.chooser.configure(values=['Latest run', *view['runs']])
        health = view['health']
        labels = {'empty': 'READY · START A TRAINING RUN',
                  'stale': 'UPDATES OVERDUE', 'error': 'STATUS UNAVAILABLE'}
        self.health.configure(text=labels.get(health, health.upper()),
                              fg='#ffb88c' if health in ('error', 'stale', 'failed') else ACCENT)
        self.notice.configure(text=view['notice'])
        subject = (data.get('tag') or {}).get('name') or data.get('task')
        self.target.configure(text=f'Trying to generate: {subject}' if subject else
                              'Trying to generate: waiting for a subject')
        self.files.configure(state='normal' if view['run_dir'] else 'disabled')
        active = health in ('running', 'paused', 'stale')
        self.pause_button.configure(state='normal' if active else 'disabled',
                                    text='Resume' if health=='paused' else 'Pause')
        self.stop_button.configure(state='normal' if active else 'disabled')
        stamp = data.get('updated_at', 'No run updates yet')
        self.footer.configure(text=f'Last update: {stamp}   ·   Refreshing every second')
        fingerprint = json.dumps((view['run_dir'], data), sort_keys=True)
        if fingerprint == self.last_render:
            return
        self.last_render = fingerprint
        for name, widget in zip(STAGES, self.stage_labels):
            widget.configure(fg=ACCENT if data.get('stage') == name else DIM)
        self.task.configure(text=f'Image goal: {subject}' if subject else 'No subject selected')
        metrics = data.get('metrics', {})
        self.values['Attempt'].configure(text=str(data.get('attempt', 'Not started')))
        for title, key in [('Reader acceptance', 'reader_acceptance'), ('Independent accuracy', 'independent_accuracy')]:
            value = metrics.get(key)
            self.values[title].configure(text='Not measured' if value is None else f'{value:.1%}')
        self.values['Checkpoint'].configure(text=str(data.get('checkpoint') or 'None saved'))
        for item in self.reader_tree.get_children():
            self.reader_tree.delete(item)
        for i, reader in enumerate(data.get('readers', [])):
            self.reader_tree.insert('', 'end', iid=str(i), values=(reader.get('name', 'Unnamed reader'),
                reader.get('observation', 'No observation'), reader.get('difference', 'No explicit measure')))
        self.write(self.reader_detail, 'Select a reader to inspect its complete recorded response.'
                   if data.get('readers') else 'No reader responses recorded yet.')
        self.write(self.activity, '\n\n'.join(f"{e.get('time', '')}  {e.get('stage', '')}\n{e.get('message', '')}"
                   for e in data.get('events', [])) or 'No experiment activity recorded yet.')
        training = data.get('training', {})
        self.training_status.configure(text=(f"{training.get('examples', 0)} examples · "
            f"{training.get('rounds', 0)} blocks · loss {training.get('loss_before', '—')} → {training.get('loss_after', '—')}"))
        for item in self.block_tree.get_children():
            self.block_tree.delete(item)
        for row in data.get('block_examples', []):
            def number(value):
                return 'Not measured' if value is None else f'{value:.5f}'
            self.block_tree.insert('', 'end', values=(row['tag'], row['kind'], number(row.get('loss')),
                number(row.get('weight')), number(row.get('trained_mass')), number(row.get('gain'))))
        self.write(self.outcome_text, '\n'.join(f"{o['tag']['name']}: {o['outcome']} — {o['reason']}"
            for o in data.get('outcomes', [])) or 'Tags will be recorded as passed or given up, with the reason.')
        self.draw_image()
        self.draw_chart()
        self.draw_reference()
        from datetime import datetime
        standard=data.get('learning_standard', {})
        quality=data.get('quality', {})
        lines=[f"Current standard: {standard.get('level', -1)+1} · {data.get('task_kind', 'learning')}"] if standard else ['This run has no quality standard recorded.']
        for dimension in ('recognition', 'clarity', 'shape_accuracy', 'detail', 'artifact_free'):
            if dimension in standard:
                measured=quality.get('minimum') if dimension=='recognition' else quality.get('quality', {}).get(dimension)
                lines.append(f"{dimension.replace('_', ' ').title()}: required {standard[dimension]:.0%} · measured {measured:.0%}" if measured is not None else f"{dimension.replace('_', ' ').title()}: required {standard[dimension]:.0%} · awaiting assessment")
        lines.append('Reviews occur by time or completed subjects; failed reviews return to training.')
        self.write(self.standard_text, '\n'.join(lines))
        self.render_research(data)
        self.review_tree.delete(*self.review_tree.get_children())
        for row in data.get('review_schedule', []):
            self.review_tree.insert('', 'end', values=(row['tag']['name'],row['status'],row['level_passed']+1 if row['level_passed']>=0 else 'Unassessed',row['reviews'],datetime.fromtimestamp(row['next_review_at']).strftime('%b %d %H:%M')))

    def draw_reference(self):
        """Keep online references distinct from model-generated outputs."""
        cv = self.reference_preview
        cv.delete('all')
        w, h = max(1, cv.winfo_width()), max(1, cv.winfo_height())
        data = (self.snapshot or {}).get('data') or {}
        self.reference_picture = None
        message = 'No online reference used for this tag.'
        if data.get('reference_image'):
            try:
                from PIL import Image, ImageTk
                path = image_path(self.snapshot['run_dir'], data['reference_image'])
                with _open_picture(path) as source:
                    source.thumbnail((max(1,w-30), max(1,h-30)))
                    self.reference_picture = ImageTk.PhotoImage(source.convert('RGB'))
                cv.create_image(w/2, h/2, image=self.reference_picture)
                return
            except Exception as exc:
                message = f'Reference unavailable: {exc}'
        cv.create_text(w/2, h/2, text=message, fill=DIM, width=max(100,w-40))

    def command(self, name):
        """Route control requests to the selected runner, outside the rendering code."""
        from controller import request
        from tkinter import messagebox
        try:
            if not self.snapshot or not self.snapshot['run_dir']:
                return
            if name == 'pause' and self.snapshot['health'] == 'paused':
                name = 'resume'
            request(self.snapshot['run_dir'], name)
            self.notice.configure(text=f'{name.title()} requested. Waiting for the runner to acknowledge.')
        except Exception as exc:
            messagebox.showerror('Training control', str(exc), parent=self.root)

    def start_dialog(self):
        """Expose real budgets and local reader choices before launching work."""
        from experiment import Config
        from controller import start
        from tkinter import messagebox
        dialog = tk.Toplevel(self.root)
        dialog.title('Start centering training')
        dialog.configure(bg=BG)
        dialog.transient(self.root)
        body = ttk.Frame(dialog, padding=20)
        body.pack(fill='both', expand=True)
        self.label(body, 'Generate → read → train → repeat', 15, ACCENT).grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,15))
        values = {}
        defaults = Config()
        fields = [('tasks', 'Subjects (0 = learn continuously)'), ('attempts', 'Initial attempts per subject'),
                  ('stagnation', 'Stalled attempts before search'), ('recovery_attempts', 'Attempts after search'),
                  ('epochs', 'Training passes per attempt'), ('side', 'Native image resolution'),
                  ('pass_score', 'Required score per reader (100%)'), ('subject', 'Fixed subject (blank = random)')]
        for index, (key, title) in enumerate(fields, 1):
            self.label(body, title).grid(row=index,column=0,sticky='w',padx=(0,15),pady=5)
            values[key] = tk.StringVar(value=str(getattr(defaults,key)))
            ttk.Entry(body,textvariable=values[key],width=35,state='readonly' if key=='pass_score' else 'normal').grid(row=index,column=1,sticky='ew')
        row = len(fields)+1
        self.label(body,'Reader models (comma-separated)').grid(row=row,column=0,sticky='w',padx=(0,15),pady=6)
        readers = tk.StringVar(value=', '.join(defaults.readers))
        ttk.Entry(body,textvariable=readers,width=55).grid(row=row,column=1,sticky='ew')
        search = tk.BooleanVar(value=True)
        ttk.Checkbutton(body,text='Search online for references when progress stalls',variable=search).grid(row=row+1,column=0,columnspan=2,sticky='w',pady=8)
        resume = tk.BooleanVar(value=True)
        data = (self.snapshot or {}).get('data') or {}
        checkpoint = data.get('checkpoint')
        source_run = (self.snapshot or {}).get('run_dir')
        if checkpoint:
            ttk.Checkbutton(body,text='Continue the selected model and its accumulated training block',variable=resume).grid(row=row+2,column=0,columnspan=2,sticky='w')
        def launch():
            try:
                supplied = {key:(float(v.get()) if key=='pass_score' else v.get() if key=='subject' else int(v.get())) for key,v in values.items()}
                config = Config(**supplied, search=search.get(), readers=tuple(n.strip() for n in readers.get().split(',') if n.strip()))
                source = Path(source_run)/checkpoint if checkpoint and resume.get() else None
                self.launched = start(self.state,config,resume=source)
                self.selected = None
                self.run.set('Latest run')
                self.notice.configure(text='Starting training. Loading local vision readers may take a moment.')
                self.wake.set()
                dialog.destroy()
            except Exception as exc:
                messagebox.showerror('Could not start training',str(exc),parent=dialog)
        ttk.Button(body,text='Start training',command=launch).grid(row=row+3,column=1,sticky='e',pady=(15,0))

    def build_research(self):
        """The research side of the generation system, in the window.

        Intention: Andrew, 2026-09-08 — research is where new kinds of images
        come from, so what research read, which concepts it grounded, and why
        the next subject was chosen belong on screen with everything else the
        run is doing, not only in the evidence file.
        """
        page = ttk.Frame(self.book, padding=12)
        self.book.add(page, text='Research & concepts')
        self.research_reason = self.label(page, 'No subject chosen yet.', 11, ACCENT)
        self.research_reason.pack(anchor='w', pady=(0, 8))
        self.label(page, 'A candidate term becomes a concept only when a reader, '
                         'describing a real image, uses it.', 10, DIM).pack(anchor='w', pady=(0, 8))
        self.research_text = self.textbox(page, 8)
        self.write(self.research_text, 'No research pass recorded yet.')
        self.proposal_tree = self.table(page, ('Next subject', 'Kind', 'Support',
                                               'Held', 'Why this one'), (200, 130, 80, 80, 420))
        self.concept_text = self.textbox(page, 6)
        self.write(self.concept_text, 'No concepts grounded yet.')

    def render_research(self, data):
        """Intention: show the research pass, the population, and the ranked
        next subjects exactly as the run published them — nothing recomputed
        in the window, so the display cannot disagree with the run."""
        self.research_reason.configure(text='Why this subject: ' + str(
            data.get('chosen_reason') or 'not recorded for this subject'))
        research = data.get('research')
        if research:
            lines = [f"Researched: {research.get('subject', '')}",
                     f"References read: {research.get('references', 0)}",
                     f"Candidate terms proposed: {research.get('proposed', 0)}",
                     f"Already grounded among them: {len(research.get('already_known', []))}"
                     f" ({research.get('coverage', 0):.0%} of what research proposed)"]
            if research.get('titles'):
                lines.append('Sources: ' + ' · '.join(t for t in research['titles'] if t))
            if research.get('already_known'):
                lines.append('Reused concepts: ' + ', '.join(research['already_known']))
            for error in research.get('errors', []):
                lines.append('Research error: ' + error)
            self.write(self.research_text, '\n'.join(lines))
        else:
            self.write(self.research_text,
                       'No research result recorded for this subject yet.')
        self.proposal_tree.delete(*self.proposal_tree.get_children())
        for row in data.get('proposals', []):
            self.proposal_tree.insert('', 'end', values=(
                row.get('subject', ''), row.get('kind', ''), row.get('support', 0),
                f"{row.get('coverage', 0):.0%}", row.get('reason', '')))
        concepts = data.get('concepts') or {}
        if concepts:
            lines = [f"{concepts.get('grounded', 0)} concepts grounded from "
                     f"{concepts.get('candidates', 0)} candidate terms across "
                     f"{concepts.get('subjects', 0)} researched subjects.",
                     f"{concepts.get('population_pairs', 0)} concept pairs held in the "
                     f"population (generation does not read them yet)."]
            if concepts.get('for_subject'):
                lines.append('This subject is made of: ' + ', '.join(concepts['for_subject']))
            if concepts.get('newest'):
                lines.append('Population: ' + ', '.join(concepts['newest']))
            self.write(self.concept_text, '\n'.join(lines))
        else:
            self.write(self.concept_text, 'No concepts grounded yet. Concepts appear once a '
                                          'reader names something while describing an image.')

    def build_spaces(self):
        """Requests and feedback live beside a separate, persistent image history for each subject."""
        page=ttk.Frame(self.book,padding=12)
        self.book.add(page,text='Your images')
        top=ttk.Frame(page)
        top.pack(fill='x',pady=(0,10))
        self.prompt=tk.StringVar()
        ttk.Entry(top,textvariable=self.prompt,width=45).pack(side='left',fill='x',expand=True)
        self.label(top,'  Pace (seconds) ').pack(side='left')
        self.request_pace=tk.StringVar(value='0')
        ttk.Entry(top,textvariable=self.request_pace,width=6).pack(side='left',padx=5)
        ttk.Button(top,text='Request image',command=self.submit_request).pack(side='left')
        self.user_status=self.label(page,'Request any subject. Pace is the minimum interval between its attempts.',10,DIM)
        self.user_status.pack(anchor='w',pady=(0,8))
        body=ttk.Frame(page)
        body.pack(fill='both',expand=True)
        left=ttk.Frame(body,width=240)
        left.pack(side='left',fill='y',padx=(0,12))
        self.space_list=tk.Listbox(left,bg=PANEL,fg=FG,selectbackground='#31536a',
                                  exportselection=False,width=28,font=('Segoe UI',10))
        self.space_list.pack(fill='both',expand=True)
        self.space_list.bind('<<ListboxSelect>>',self.select_space)
        right=ttk.Frame(body)
        right.pack(side='left',fill='both',expand=True)
        self.space_title=self.label(right,'Select a subject',12,ACCENT)
        self.space_title.pack(anchor='w')
        history=ttk.Frame(right)
        history.pack(fill='x',pady=5)
        self.history_choice=tk.StringVar()
        self.history_combo=ttk.Combobox(history,textvariable=self.history_choice,state='readonly',width=45)
        self.history_combo.pack(side='left',fill='x',expand=True)
        self.history_combo.bind('<<ComboboxSelected>>',self.select_space_image)
        self.space_pace=tk.StringVar(value='0')
        ttk.Entry(history,textvariable=self.space_pace,width=6).pack(side='left',padx=5)
        ttk.Button(history,text='Set pace',command=self.set_space_pace).pack(side='left')
        self.space_canvas=tk.Canvas(right,bg=PANEL,highlightthickness=0,height=200,width=350)
        self.space_canvas.pack(fill='both',expand=True)
        self.space_canvas.bind('<Configure>',lambda _e:self.draw_space_image())
        feedback=ttk.Frame(right)
        feedback.pack(fill='x',pady=(8,0))
        self.label(feedback,'Your rating (0–100):').pack(side='left')
        self.rating=tk.StringVar(value='50')
        ttk.Entry(feedback,textvariable=self.rating,width=5).pack(side='left',padx=5)
        self.feedback_text=tk.StringVar()
        ttk.Entry(feedback,textvariable=self.feedback_text,width=30).pack(side='left',fill='x',expand=True,padx=5)
        ttk.Button(feedback,text='Send feedback',command=self.submit_feedback).pack(side='left')

    def refresh_spaces(self, records):
        """Update the subject list while preserving the image the user is reviewing."""
        before=self.space_records
        self.space_records=records
        labels=[f"{r['tag']['name']}  ·  {r.get('status','')}" for r in records]
        if tuple(self.space_list.get(0,'end'))!=tuple(labels):
            self.space_list.delete(0,'end')
            for label in labels:self.space_list.insert('end',label)
            for i,r in enumerate(records):
                if r['tag']['tag_id']==self.space_selected:self.space_list.selection_set(i)
        if self.space_selected:
            current=next((r for r in records if r['tag']['tag_id']==self.space_selected),None)
            prior=next((r for r in before if r['tag']['tag_id']==self.space_selected),None)
            if current and current!=prior:self.populate_space(current,reset=False)

    def select_space(self,_event=None):
        """Each selected subject owns its preview, history and pacing controls."""
        selection=self.space_list.curselection()
        if not selection:return
        record=self.space_records[selection[0]]
        self.space_selected=record['tag']['tag_id']
        self.populate_space(record,reset=True)

    def populate_space(self,record,reset):
        """Do not move a feedback target underneath the user's cursor when new images arrive."""
        self.space_title.configure(text=f"Image goal: {record['tag']['name']} · {record.get('status','')}")
        images=record.get('images',[])
        labels=[f"{i+1}. {r.get('kind','attempt')} · {Path(r['path']).name} · {r.get('score','unrated')}" for i,r in enumerate(images)]
        self.history_combo.configure(values=labels)
        if reset:
            self.space_pace.set(str(record.get('pace_seconds',0)))
            self.space_image_selected=images[-1]['path'] if images else None
        index=next((i for i,r in enumerate(images) if r['path']==self.space_image_selected),None)
        if index is not None:self.history_combo.current(index)
        elif images:
            self.history_combo.current(len(images)-1)
            self.space_image_selected=images[-1]['path']
        else:self.history_choice.set('No images yet')
        self.draw_space_image()

    def select_space_image(self,_event=None):
        """Feedback attaches to the exact historical image selected here."""
        record=next((r for r in self.space_records if r['tag']['tag_id']==self.space_selected),None)
        index=self.history_combo.current()
        if record and 0<=index<len(record.get('images',[])):
            self.space_image_selected=record['images'][index]['path']
            self.draw_space_image()

    def draw_space_image(self):
        """Display only an image from this project's retained subject space."""
        cv=self.space_canvas
        cv.delete('all')
        w,h=max(1,cv.winfo_width()),max(1,cv.winfo_height())
        self.space_picture=None
        message='This subject’s images will appear here.'
        record=next((r for r in self.space_records if r['tag']['tag_id']==self.space_selected),{})
        selected=next((r for r in record.get('images',[]) if r['path']==self.space_image_selected),{})
        approved=fully_recognised(selected.get('recognition'))
        if self.space_image_selected and not approved:
            message='Not shown: this image needs 100% recognition from every reader. Retained for retraining.'
        if self.space_image_selected and approved:
            try:
                from PIL import Image,ImageTk
                path=image_path(self.state,str(Path(self.space_image_selected).resolve()))
                with _open_picture(path) as source:
                    source.thumbnail((max(1,w-20),max(1,h-20)))
                    self.space_picture=ImageTk.PhotoImage(source.convert('RGB'))
                cv.create_image(w/2,h/2,image=self.space_picture)
                return
            except Exception as exc:message=str(exc)
        cv.create_text(w/2,h/2,text=message,fill=DIM,width=max(100,w-30))

    def submit_request(self):
        """Your requested image receives priority over automatic subject selection."""
        from spaces import send
        try:
            subject=self.prompt.get().strip()
            pace=float(self.request_pace.get())
            if not subject or len(subject)>500 or not 0<=pace<=86400:raise ValueError('Enter a subject and a pace from 0 to 86400 seconds.')
            send(self.state,'request',subject=subject,pace_seconds=pace)
            self.user_status.configure(text=f'Queued your image: {subject}')
            self.prompt.set('')
        except Exception as exc:self.user_status.configure(text=str(exc))

    def set_space_pace(self):
        """Each subject's minimum attempt interval is independent of other subjects."""
        from spaces import send
        try:
            record=next(r for r in self.space_records if r['tag']['tag_id']==self.space_selected)
            pace=float(self.space_pace.get())
            if not 0<=pace<=86400:raise ValueError('Pace must be between 0 and 86400 seconds.')
            send(self.state,'pace',tag=record['tag'],pace_seconds=pace)
            self.user_status.configure(text=f'Pace requested: at least {pace:g} seconds between this subject’s attempts.')
        except Exception as exc:self.user_status.configure(text=str(exc))

    def submit_feedback(self):
        """A user rating changes that example's training evidence; written corrections also reach the reader."""
        from spaces import send
        try:
            if not self.space_image_selected:raise ValueError('Select an image first.')
            score=float(self.rating.get())/100
            if not 0<=score<=1:raise ValueError('Rating must be from 0 to 100.')
            send(self.state,'feedback',image_path=self.space_image_selected,score=score,text=self.feedback_text.get().strip())
            self.user_status.configure(text='Feedback queued for this image. Its subject will be revisited.')
            self.feedback_text.set('')
        except Exception as exc:self.user_status.configure(text=str(exc))

    def show_reader(self, _event=None):
        """Show complete structured evidence rather than only the clipped table row."""
        items = self.reader_tree.selection()
        if items and self.snapshot and self.snapshot['data']:
            reader = self.snapshot['data'].get('readers', [])[int(items[0])]
            self.write(self.reader_detail, json.dumps(reader, indent=2, ensure_ascii=False))

    def draw_image(self):
        """Render the recorded attempt with its aspect ratio and visible failure reason."""
        canvas = self.preview
        canvas.delete('all')
        width, height = max(1, canvas.winfo_width()), max(1, canvas.winfo_height())
        data = (self.snapshot or {}).get('data') or {}
        # Intention (Andrew, 2026-09-08): an image is shown only when every
        # reader recognised it at 100%. When it is withheld the run says why,
        # and that reason belongs where the image would have been.
        message = data.get('withheld') or 'No image generated yet\n\nGenerated attempts will appear here.'
        self.picture = None
        approval=data.get('image_approval') or {}
        approved=fully_recognised(approval) and approval.get('image')==data.get('image')
        if data.get('image') and not approved:
            message='Not shown: this image has no complete 100% reader approval.'
        if data.get('image') and approved:
            try:
                path = image_path(self.snapshot['run_dir'], data['image'])
                from PIL import Image, ImageTk
                with _open_picture(path) as source:
                    source.thumbnail((max(1, width-24), max(1, height-52)))
                    self.picture = ImageTk.PhotoImage(source.convert('RGB'))
                canvas.create_image(width/2, height/2-12, image=self.picture)
                canvas.create_text(width/2, height-18, text=f"Attempt {data['attempt']} · {path.name}", fill=DIM)
                return
            except Exception as exc:
                message = f'Image unavailable\n{exc}'
        subject = (data.get('tag') or {}).get('name') or data.get('task')
        if subject:
            message = f'Trying to generate: {subject}\n\n{message}'
        canvas.create_text(width/2, height/2, text=message, fill=DIM,
                           font=('Segoe UI', 12), justify='center', width=max(100, width-40))

    def draw_chart(self):
        """Keep reader and independent scores separate, with a fixed 0–100% scale."""
        cv = self.chart
        cv.delete('all')
        w, h = max(100, cv.winfo_width()), max(100, cv.winfo_height())
        rows = ((self.snapshot or {}).get('data') or {}).get('history', [])
        if not rows:
            cv.create_text(w/2, h/2, text='No measurements yet', fill=DIM)
            return
        cv.create_text(4, 12, text='100%', anchor='w', fill=DIM)
        cv.create_text(4, h-24, text='0%', anchor='w', fill=DIM)
        cv.create_text(w/2, h-8, text='Recorded attempts →', fill=DIM)
        for key, color in [('reader_acceptance', ACCENT), ('independent_accuracy', '#7dadff')]:
            previous = None
            for i, row in enumerate(rows):
                value = row.get(key)
                if value is None:
                    previous = None
                    continue
                x = 43 + i * max(1, w-56) / max(1, len(rows)-1)
                y = h-25 - value * (h-40)
                if previous:
                    cv.create_line(*previous, x, y, fill=color, width=2)
                cv.create_oval(x-2, y-2, x+2, y+2, fill=color, outline=color)
                previous = (x, y)

    def open_files(self):
        """Open the selected run's actual evidence folder."""
        if self.snapshot and self.snapshot['run_dir']:
            os.startfile(self.snapshot['run_dir'])

    def notes(self):
        """Open the founding definition in the user's configured text application."""
        os.startfile(PROJECT / 'docs' / 'CENTERING.md')

    def close(self):
        """Closing an observer stops its polling, never the experiment it observes."""
        self.closed.set()
        self.wake.set()
        timer = getattr(self, "timer", None)
        if timer is not None:
            try:
                self.root.after_cancel(timer)
            except Exception:  # Intention: the window is closing; a timer already gone needs no cancel.
                pass
        try:
            self.root.destroy()
        except Exception:  # Intention: the window is closing; a root already destroyed is the end we want.
            pass



def main():
    """Launch the normal project interface; allow a separate evidence root for tests."""
    parser = argparse.ArgumentParser(description='CENTERING_IMAGE live experiment observer')
    parser.add_argument('--state', type=Path, default=STATE)
    parser.add_argument('--observe-only',action='store_true',help='Inspect history without automatically starting learning')
    args = parser.parse_args()
    root = tk.Tk()
    observer=Observer(root, args.state)
    if not args.observe_only:
        def begin():
            from controller import ensure_learning
            try:observer.launched=ensure_learning(args.state)
            except Exception as exc:
                observer.notice.configure(text=f'Could not start learning: {exc}')
        root.after(250,begin)
    root.mainloop()


if __name__ == '__main__':
    main()


def _open_picture(source):
    """Intention (Andrew, 2026-11-13: "everything should run from dehydrated forms"; BUILD_LOG 1592c): a picture is
    opened from its small form first when the warp is beside this code (warp2/tags/media/pictures.py); the project on
    its own, with no warp beside it, opens the file as before. Looked up at each call, so the order things are loaded
    in cannot leave this reading files for good."""
    try:
        from warp2.tags.media.pictures import open_picture
    except ImportError:  # fault: ok - the project alone, with no warp beside it, opens the file itself
        from PIL import Image
        return Image.open(source)
    return open_picture(source)
