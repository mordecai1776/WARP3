# WARP2/warp2/tags/media/tests/test_media_tags.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/media/tests/test_media_tags.py
#  Used by   : pytest.
#  Uses      : warp2/tags/media/{door,flower_signature}.py,
#              projects/behemoth_eye/eye/heads/{readers,tag_tokens,web}.py,
#              warp2/train/{training_blocks,block_sides}.py.
#  Description:
#    Verifies dehydrated tag representation and bit-for-bit retrieval for 2-D
#    images (including Flower-of-Life rotation invariance and reconstruction),
#    video (2-D in time with BaseDiff), audio (1-D in time), 3-D volumes, and
#    datasets.
#  User intention (Andrew, 2026-11-11; 2026-11-12): store and work with images,
#    video, audio, 3D with time, and datasets in dehydrated tags. BUILD_LOG 1582.
# ============================================================================
"""Intention: tests that pictures, video, sound, 3D volumes, and datasets are kept and read back as dehydrated tags."""

from pathlib import Path

import numpy as np
from PIL import Image

from projects.behemoth_eye.eye.heads.readers import PictureReader, SoundSamplesReader
from projects.behemoth_eye.eye.heads.tag_tokens import is_media_tag_entry, tokens_of
from projects.behemoth_eye.eye.heads.web import WebReader
from warp2.tags.media import (
    MEDIA_DOORS,
    MediaDoor,
    flower_reconstruct,
    flower_signature,
    media_door_of,
    media_home,
)
from warp2.train.block_sides import side_tags
from warp2.train.training_blocks import TrainingBlockIngestor


def _make_asymmetric_image(h: int = 32, w: int = 32) -> np.ndarray:
    """Intention: an asymmetric RGB image (H, W, 3) uint8 so rotations change orientation."""
    yy, xx = np.meshgrid(np.linspace(-1.0, 1.0, h), np.linspace(-1.0, 1.0, w), indexing="ij")
    r = np.sqrt(xx * xx + yy * yy)
    ring = (np.cos(r * 6.0) * 80.0 + 128.0).clip(0, 255)
    wedge = ((xx > 0.15) & (np.abs(yy) < 0.25)).astype(np.float32) * 90.0
    ch0 = (ring + wedge).clip(0, 255).astype(np.uint8)
    ch1 = (ring * 0.7).clip(0, 255).astype(np.uint8)
    ch2 = (255.0 - ring * 0.5).clip(0, 255).astype(np.uint8)
    return np.stack([ch0, ch1, ch2], axis=-1)


def test_flower_of_life_signature_is_rotation_invariant_and_reconstructs():
    """Intention: flower_signature extracts radial rings + 8-angle circle averages, invariant under 180 deg rotation."""
    img = _make_asymmetric_image(48, 48)
    chw = np.transpose(img, (2, 0, 1)).astype(np.float32) / 255.0
    rotated_180 = np.rot90(chw, k=2, axes=(1, 2))

    sig0 = flower_signature(chw)
    sig180 = flower_signature(rotated_180)

    assert isinstance(sig0, dict)
    assert sig0["flower_tag"].startswith("<fl:")
    assert len(sig0["three_angles"]) == 3
    assert len(sig0["five_angles"]) == 5
    # Radial rings and canonical flower tag are invariant under 180-degree rotation
    assert sig0["flower_tag"] == sig180["flower_tag"]
    assert np.allclose(sig0["radial_rings"], sig180["radial_rings"], atol=1e-4)
    # And the canonical angle differs by ~180 degrees
    angle_diff = abs((sig180["angle_deg"] - sig0["angle_deg"]) % 360.0)
    assert abs(angle_diff - 180.0) < 5.0

    # Reconstruct an approximate 2-D field from the 8-angle FlowerPicture circle averages
    sections, rec = flower_reconstruct(chw)
    assert len(sections) == 8
    assert rec.shape == (3, 48, 48)


def test_picture_kept_as_dehydrated_tag_reads_back_after_file_moves_to_deep_storage(tmp_path: Path):
    """Intention: a picture dehydrated into MediaDoor reads back bit-for-bit via PictureReader after .png deletion."""
    home = media_home(tmp_path)
    door = media_door_of(home)
    img_arr = _make_asymmetric_image(24, 32)
    png_path = tmp_path / "sample_concept.png"
    Image.fromarray(img_arr, mode="RGB").save(png_path)

    reader = PictureReader()
    before_arr, before_meta = reader.read(png_path)

    manifest = door.keep_picture(png_path, subject="sacred_geometry")
    assert manifest["media_tag"].startswith("<mt:")
    assert manifest["flower"]["flower_tag"].startswith("<fl:")
    assert door.has(png_path)

    # Move/remove original file (simulating deep storage archival)
    png_path.unlink()
    assert not png_path.exists()

    # PictureReader falls back to MEDIA_DOORS and returns the exact array bit-for-bit
    after_arr, after_meta = reader.read(png_path)
    assert np.array_equal(before_arr, after_arr)
    assert after_meta.shape == "2-D"

    # Also read directly via MediaDoor.read_picture
    by_door_arr, by_door_meta = door.read_picture(png_path)
    assert np.array_equal(before_arr, by_door_arr)
    assert by_door_meta.modality == "picture"


def test_video_audio_and_3d_kept_as_dehydrated_tags_with_time_and_base_diff(tmp_path: Path):
    """Intention: 2-D in time (video), 1-D in time (audio), and 3-D volumes dehydrate and read back bit-for-bit."""
    door = MediaDoor(tmp_path / "media_small")
    MEDIA_DOORS[str(door.home)] = door

    # 1. Video (C=3, H=16, W=16, T=4) where frames share 90% of pixels with frame 0
    base_frame = np.linspace(0.0, 1.0, 3 * 16 * 16, dtype=np.float32).reshape(3, 16, 16)
    frames = []
    for t_idx in range(4):
        f = base_frame.copy()
        f[:, t_idx, :] = float(t_idx) * 0.25
        frames.append(f)
    video = np.stack(frames, axis=-1)  # (3, 16, 16, 4)

    clip_path = tmp_path / "clip.mp4"
    vid_manifest = door.keep_media(
        modality="video",
        data=video,
        source_path=clip_path,
        subject="moving_light",
        timed=True,
        fps=24.0,
    )
    assert vid_manifest["timed"] is True
    assert len(vid_manifest["frame_places"]) == 4
    assert len(vid_manifest["time_tags"]) == 4
    assert vid_manifest["flower"]["flower_tag"].startswith("<fl:")

    got_vid = door.read_media(clip_path)
    assert got_vid is not None
    read_vid, vid_kept = got_vid
    assert np.array_equal(video, read_vid)
    assert vid_kept["modality"] == "video"

    # 2. Audio (channels=1, samples=64) read back through SoundSamplesReader after WAV file is gone
    audio = (np.sin(np.linspace(0.0, 6.28, 64)) * 32767.0).astype(np.int16)[None, :]
    fake_wav = tmp_path / "tone.wav"
    aud_manifest = door.keep_media(
        modality="sound samples",
        data=audio,
        meta={"rates": {"sample_rate": 16000}, "extra": {"sample_width": 2}},
        source_path=fake_wav,
        subject="sine_tone",
        timed=True,
        sample_rate=16000,
    )
    assert aud_manifest["media_tag"].startswith("<mt:")
    s_reader = SoundSamplesReader()
    read_aud, aud_meta = s_reader.read(fake_wav)
    assert np.array_equal(audio, read_aud)
    assert aud_meta.rates["sample_rate"] == 16000

    # 3. 3-D volume (C=1, D=4, H=8, W=8)
    vol3d = (np.arange(1 * 4 * 8 * 8, dtype=np.float32).reshape(1, 4, 8, 8) / 256.0)
    vol_manifest = door.keep_media(modality="3d", data=vol3d, media_id="voxel_1", subject="voxel_field")
    got_vol = door.read_media("voxel_1")
    assert got_vol is not None
    read_vol, vol_kept = got_vol
    assert np.array_equal(vol3d, read_vol)
    assert vol_kept["modality"] == "3d"
    assert vol_manifest["flower"]["flower_tag"].startswith("<fl:")


def test_dataset_dehydration_and_web_reader_and_training_block_wiring(tmp_path: Path):
    """Intention: datasets and visual training blocks keep dehydrated media tags and round-trip through WebReader."""
    home = media_home(tmp_path)
    door = media_door_of(home)

    img_arr = _make_asymmetric_image(16, 16)
    png_path = tmp_path / "flower_tile.png"
    Image.fromarray(img_arr, mode="RGB").save(png_path)
    pic_manifest = door.keep_picture(png_path, subject="tile_subject")

    ds_manifest = door.keep_dataset(
        name="tile_dataset_v1",
        subject="tile_subject",
        modality="picture",
        samples=[
            {"media_tag": pic_manifest["media_tag"], "prompt": "a tile"},
            {"prompt": "text only item", "score": 0.95},
        ],
    )
    assert ds_manifest["count"] == 2
    assert is_media_tag_entry(pic_manifest)
    assert is_media_tag_entry(ds_manifest)

    loaded_ds = door.read_dataset("tile_dataset_v1")
    assert loaded_ds is not None
    assert loaded_ds["count"] == 2

    # WebReader & tokens_of round-trip both picture and dataset manifests
    web = WebReader()
    pic_tokens_data, pic_meta = web.read(pic_manifest)
    assert pic_meta.extra["form"] == "dehydrated media tag"
    re_pic = web.write(pic_tokens_data, pic_meta)
    assert re_pic["media_tag"] == pic_manifest["media_tag"]
    assert re_pic["flower"]["flower_tag"] == pic_manifest["flower"]["flower_tag"]

    ds_tokens_data, ds_meta = web.read([pic_manifest, ds_manifest])
    assert ds_meta.extra["form"] == "dehydrated media tags"
    re_list = web.write(ds_tokens_data, ds_meta)
    assert len(re_list) == 2
    assert re_list[1]["samples"] == ds_manifest["samples"]

    # TrainingBlockIngestor.ingest_visual automatically dehydrates reference_path into media_tag + flower_tag
    ingestor = TrainingBlockIngestor(tmp_path)
    bid = ingestor.ingest_visual(
        subject="tile_subject",
        status="approved",
        approved=True,
        rounds=1,
        reference_path=str(png_path),
        reader_score=0.92,
    )
    assert bid
    blocks = ingestor._read_blocks_from_file(limit=5)
    block = next(b for b in blocks if b.block_id == bid)
    assert block.positive.get("media_tag") == pic_manifest["media_tag"]
    assert block.positive.get("flower_tag") == pic_manifest["flower"]["flower_tag"]

    # And side_tags turns the block's dehydrated_media into TagToken dicts for the Eye
    tags = side_tags(block, "positive")
    assert any(t.get("name") == pic_manifest["media_tag"] for t in tags)

    # Epoch separation and close run cleanly on MediaDoor
    rep = door.separate_epoch(max_tensors=16, time_budget_s=0.2)
    assert "gain_bytes" in rep and "inspected" in rep
    door.close()
    MEDIA_DOORS.pop(str(home), None)
