from evaluation.experiments.synthetic_carrier_cadence import SCENES, _scene, cadence, generate


def test_actual_encoded_flash_is_positive_and_missed_entirely(tmp_path):
    path = tmp_path / "flash.mp4"
    labels = generate("envelope_flash", path)
    report = cadence(path, labels)
    assert report["actual_grid_frames"] == [0, 30, 60]
    assert report["sampled_negative_frames"] == [0, 30, 60]
    assert not report["sampled_positive_frames"]
    assert report["uncovered_positive_frame_count"] == 9
    assert report["positive_windows"] == [
        {"start_ms": 400, "last_frame_ms": 667, "has_grid_sample": False}
    ]


def test_pair_labels_are_two_distinct_values_and_blank_after_cut():
    frame, boxes = _scene("screen_pair_cut", 30)
    assert frame.shape == (520, 920, 3)
    assert len(boxes) == 2 and boxes[0][0] + boxes[0][2] < boxes[1][0]
    blank, boxes = _scene("screen_pair_cut", 60)
    assert not boxes and (blank == blank[0, 0]).all()


def test_invoice_order_only_control_has_ink_but_no_address_truth():
    scene = SCENES[2]
    original, targets = _scene(scene, 15)
    order_only, no_targets = _scene(scene, 49)
    assert len(targets) == 1 and not no_targets
    assert order_only.std() > 1
    assert original.shape == order_only.shape
