"""FR-DI-08: shortest path properties."""

from hypothesis import given
from hypothesis import strategies as st

from gitv.domain.dependencies.graph import reachable, shortest_paths

nodes = st.sampled_from(list("abcdefgh"))
graphs = st.dictionaries(nodes, st.lists(nodes, max_size=4), max_size=8)


@given(roots=st.lists(nodes, min_size=1, max_size=3), edges=graphs)
def test_fr_di_08_every_path_starts_at_a_root_and_ends_at_the_node(
    roots: list[str], edges: dict[str, list[str]]
) -> None:
    result = shortest_paths(roots, edges, lambda n: n)
    assert set(result) == reachable(roots, edges)
    for node, info in result.items():
        assert info.path[0] in roots
        assert info.path[-1] == node
        for parent, child in zip(info.path, info.path[1:], strict=False):
            assert child in edges.get(parent, [])


def test_fr_di_08_root_reached_again_counts_as_other_path() -> None:
    result = shortest_paths(["a", "b"], {"a": ["b"]}, lambda n: n)
    assert result["b"].path == ("b",)
    assert result["b"].other_paths == 1
