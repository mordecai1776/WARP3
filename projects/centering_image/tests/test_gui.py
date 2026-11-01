import os
import sys
import threading
import tkinter as tk
from pathlib import Path

try:
    from centering_image.gui import Observer, BG, PANEL, FG, ACCENT, DIM, STAGES
except ImportError:
    from gui import Observer, BG, PANEL, FG, ACCENT, DIM, STAGES
from tkinter import ttk

def test_observer_initialization():
    """Assert that the Observer initializes the GUI structure correctly."""
    # Create a mock root window
    root = tk.Tk()
    root.title('Test Root')
    root.withdraw()
    
    # Instantiate the observer
    observer = Observer(root, state=Path('projects/centering_image/state'))
    root.update_idletasks()
    
    # Assert that the root title was set
    assert 'CENTERING IMAGE' in root.title()
    
    # Assert that the geometry was set
    assert root.winfo_width() > 900, "Window width should be at least 940"
    
    # Assert that the health label exists and has text
    health_label = observer.health
    assert health_label is not None, "Health label widget should exist"
    assert 'CONNECTING' in health_label.cget('text') or 'READY' in health_label.cget('text'), \
        f"Health label text should indicate status, got: {health_label.cget('text')}"
    
    # Assert that the target label exists
    target_label = observer.target
    assert target_label is not None, "Target label widget should exist"
    
    # Assert that the stage labels were populated
    for i, name in enumerate(STAGES):
        widget = observer.stage_labels[i]
        assert widget is not None, f"Stage label for {name} should exist"
        assert name.lower() in widget.cget('text').lower(), f"Stage label text should contain '{name}'"
    
    # Assert that the notebook exists
    notebook = observer.book
    assert notebook is not None, "Notebook widget should exist"
    
    # Assert that the overview tab exists
    tab_names = [notebook.tab(t, 'text') for t in notebook.tabs()]
    assert 'Overview' in tab_names, f"Expected Overview in {tab_names}"
    
    # Assert that the preview canvas exists
    preview = observer.preview
    assert preview is not None, "Preview canvas should exist"
    
    # Assert that the reader tree exists
    reader_tree = observer.reader_tree
    assert reader_tree is not None, "Reader tree widget should exist"
    
    # Assert that the block tree exists
    block_tree = observer.block_tree
    assert block_tree is not None, "Block tree widget should exist"
    
    # Assert that the footer exists
    footer = observer.footer
    assert footer is not None, "Footer label should exist"
    
    # Assert that the pause button exists
    pause_btn = observer.pause_button
    assert pause_btn is not None, "Pause button should exist"
    
    # Assert that the stop button exists
    stop_btn = observer.stop_button
    assert stop_btn is not None, "Stop button should exist"
    
    # Assert that the files button exists
    files_btn = observer.files
    assert files_btn is not None, "Files button should exist"
    
    # Assert that the run combobox exists
    run_combo = observer.chooser
    assert run_combo is not None, "Run combobox should exist"
    
    # Assert that the label helper function works
    test_label = observer.label(root, 'Test Label', size=12, color=ACCENT)
    assert test_label is not None, "Label helper should return a widget"
    assert 'Test Label' in test_label.cget('text'), "Label text should match input"
    
    # Assert that the table helper function works
    test_table = observer.table(root, ('Col1', 'Col2'), (100, 100))
    assert test_table is not None, "Table helper should return a treeview"
    
    # Assert that the textbox helper function works
    test_box = observer.textbox(root, height=5)
    assert test_box is not None, "Textbox helper should return a text widget"
    
    # Assert that the write helper function works
    observer.write(test_box, 'Written text')
    assert 'Written text' in test_box.get('1.0', 'end'), "Write helper should update text"
    
    # Assert that the choose method exists
    assert hasattr(observer, 'choose'), "Observer should have a 'choose' method"
    
    # Assert that the poll method exists
    assert hasattr(observer, 'poll'), "Observer should have a 'poll' method"
    
    # Assert that the receive method exists
    assert hasattr(observer, 'receive'), "Observer should have a 'receive' method"
    
    # Assert that the render method exists
    assert hasattr(observer, 'render'), "Observer should have a 'render' method"
    
    # Assert that the closed event exists
    assert observer.closed is not None, "Observer should have a 'closed' event"
    
    # Assert that the wake event exists
    assert observer.wake is not None, "Observer should have a 'wake' event"
    
    # Assert that the results queue exists
    assert observer.results is not None, "Observer should have a 'results' queue"
    
    # Assert that the state variables exist
    assert hasattr(observer, 'selected'), "Observer should have a 'selected' variable"
    assert hasattr(observer, 'snapshot'), "Observer should have a 'snapshot' variable"
    assert hasattr(observer, 'picture'), "Observer should have a 'picture' variable"
    assert hasattr(observer, 'last_render'), "Observer should have a 'last_render' variable"
    assert hasattr(observer, 'space_records'), "Observer should have a 'space_records' list"
    assert hasattr(observer, 'space_selected'), "Observer should have a 'space_selected' variable"
    assert hasattr(observer, 'space_image_selected'), "Observer should have a 'space_image_selected' variable"
    
    # Assert that the root protocol is bound
    assert root.protocol('WM_DELETE_WINDOW') is not None, "Root protocol should be bound"
    
    # Assert that the style is configured
    style = ttk.Style(root)
    assert style.theme_use() == 'clam', "Style theme should be 'clam'"
    
    observer.close()

