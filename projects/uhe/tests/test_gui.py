from pathlib import Path
import sys
import tempfile
import shutil

# Import the artifact module by name from the project root
from uhe.gui import (
    MetricsChart,
    ThumbCard,
    HistoryGrid,
    LatestViewer,
    ClickableLabel,
    ZoomDialog,
    SweepConfigCard,
)

def test_metrics_chart_add_record():
    """Assert that MetricsChart correctly appends records and updates the view."""
    chart = MetricsChart()
    
    # Add a single record
    record = {"epoch": 1, "content_pct": 0.85, "modality_acc": 0.90, "metadata_acc": 0.88}
    chart.add_record(record)
    
    # Assert the internal state was updated
    assert len(chart._records) == 1
    assert chart._records[0]["epoch"] == 1
    
    # Add a second record to ensure list grows
    record2 = {"epoch": 2, "content_pct": 0.82, "modality_acc": 0.89, "metadata_acc": 0.87}
    chart.add_record(record2)
    
    assert len(chart._records) == 2
    assert chart._records[1]["epoch"] == 2
    
    # Assert clearing works
    chart.clear()
    assert len(chart._records) == 0

def test_thumb_card_click_signal():
    """Assert that ThumbCard emits the clicked signal when mouse is pressed."""
    # Create a temporary directory for the image
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        img_path = tmp_path / "thumb.png"
        
        # Create a simple 168x84 PNG (matching _THUMB_W/H constants)
        # Using PIL is common, but to be safe with explicit imports, we use a simple approach
        # or just rely on the artifact's logic if it handles existence.
        # Let's create a minimal valid PNG file.
        import struct
        import zlib
        
        def create_minimal_png(path: Path, w: int = 168, h: int = 84):
            def png_chunk(chunk_type, data):
                chunk = struct.pack(">I", len(data)) + chunk_type + data
                crc = struct.pack(">I", zlib.crc32(chunk_type + data) & 0xffffffff)
                return chunk + crc
            
            with open(path, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n") # Signature
                f.write(png_chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0)))
                raw_data = b""
                for y in range(h):
                    raw_data += b"\x00" # Filter byte
                    for x in range(w):
                        raw_data += bytes([128]) # Gray 128
                raw_data = zlib.compress(raw_data)
                f.write(png_chunk(b"IDAT", raw_data))
                f.write(png_chunk(b"IEND", b""))
        
        create_minimal_png(img_path)
        
        card = ThumbCard(png=img_path, epoch=1, pct=0.85)
        
        # Assert the card has the correct fixed size
        assert card.width() == 176 # 168 + 8 margins
        assert card.height() == 110 # 84 + 26 margins
        
        # Connect a handler to the signal
        clicked_path = None
        def on_click(p):
            nonlocal clicked_path
            clicked_path = p
        
        card.clicked.connect(on_click)
        
        # Simulate a mouse press
        card.mousePressEvent(None)
        
        # Assert the signal emitted the correct path
        assert clicked_path is not None
        assert clicked_path == img_path

def test_latest_viewer_zoom_signal():
    """Assert that LatestViewer emits zoom_requested when an image is loaded."""
    viewer = LatestViewer()
    
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        img_path = tmp_path / "latest.png"
        create_minimal_png(img_path, w=200, h=200)
        
        # Load the image
        viewer.show_png(img_path)
        
        # Assert the internal path is set
        assert viewer._last == img_path
        
        # Connect handler
        emitted_path = None
        def on_zoom(p):
            nonlocal emitted_path
            emitted_path = p
        
        viewer.zoom_requested.connect(on_zoom)
        
        # Trigger the event
        viewer.mousePressEvent(None)
        
        # Assert the signal emitted the correct path
        assert emitted_path == img_path

def test_history_grid_add_cards():
    """Assert that HistoryGrid organizes cards into rows correctly."""
    grid = HistoryGrid()
    
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        
        # Add 7 cards (3 per row + 1 starting a new row)
        for i in range(7):
            img_path = tmp_path / f"card_{i}.png"
            create_minimal_png(img_path, w=132, h=66)
            grid.add_card(img_path, epoch=i, pct=0.5)
        
        # Assert the grid has the correct number of widgets
        # The grid uses a QVBoxLayout containing QHBoxLayouts (rows)
        # We can check the count of items in the main layout
        assert grid._lay.count() == 2 #
