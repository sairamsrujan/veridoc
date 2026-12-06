import pytest

from veridoc.splits import Item, LeakageError, assign_split, bucket, check_leakage


def test_bucket_is_deterministic_and_seeded():
    assert bucket("aze_passport/00") == bucket("aze_passport/00")
    assert bucket("aze_passport/00", seed="a") != bucket("aze_passport/00", seed="b")


def test_type_is_part_of_the_key():
    # v1 bug: keying by "00.jpg" merged ten different documents.
    ids = [f"{t}/00" for t in ("alb_id", "aze_passport", "esp_id")]
    assert len({bucket(i) for i in ids}) == 3


def test_split_fractions_roughly_respected():
    splits = [assign_split(f"t/{i}") for i in range(5000)]
    frac = {s: splits.count(s) / len(splits) for s in ("train", "val", "test")}
    assert abs(frac["train"] - 0.6) < 0.03
    assert abs(frac["test"] - 0.2) < 0.03


def _items_for(group, split, n=3):
    return [Item(path=f"{group}/{k}.jpg", group=group, split=split, sha256=f"{group}-{k}")
            for k in range(n)]


def test_clean_manifest_passes():
    items = _items_for("a/00", "train") + _items_for("b/01", "test")
    check_leakage(items)


def test_mutation_group_split_across_is_caught():
    # Mutation test: the leakage check must FAIL on a deliberately leaky split.
    items = _items_for("a/00", "train")
    items[1] = Item(items[1].path, items[1].group, "test", items[1].sha256)
    with pytest.raises(LeakageError, match="group"):
        check_leakage(items)


def test_mutation_same_bytes_in_two_splits_is_caught():
    a = Item("x/1.jpg", "g1", "train", "SAMEHASH")
    b = Item("y/1.jpg", "g2", "test", "SAMEHASH")
    with pytest.raises(LeakageError, match="sha256"):
        check_leakage([a, b])


def test_mutation_duplicate_paths_are_caught():
    a = Item("00.jpg", "alb_id/00", "train", "h1")
    b = Item("00.jpg", "aze_passport/00", "train", "h2")
    with pytest.raises(LeakageError):
        check_leakage([a, b])


def test_mutation_near_duplicate_across_splits_is_caught():
    a = Item("a.jpg", "g1", "train", "h1", phash="ffffffffffffffff")
    b = Item("b.jpg", "g2", "test", "h2", phash="fffffffffffffffe")  # distance 1
    check_leakage([a, b])  # exact-only check passes
    with pytest.raises(LeakageError, match="near-duplicate"):
        check_leakage([a, b], max_phash_distance=4)


def test_shards_partition_documents_exactly():
    from veridoc.splits import parse_shard, shard_of
    ids = [f"t{t}/{i:02d}" for t in range(10) for i in range(100)]
    n = 20
    shards = [[d for d in ids if shard_of(d, n) == k] for k in range(n)]
    assert sum(len(s) for s in shards) == len(ids)
    assert len(set().union(*map(set, shards))) == len(ids)
    assert min(len(s) for s in shards) > 20
    assert parse_shard("3/20") == (3, 20)
    with pytest.raises(ValueError):
        parse_shard("20/20")
