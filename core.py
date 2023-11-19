import random


class CombinationNode:
    def __init__(self, parent, santa: str | None = None, atnas: str | None = None):
        self.parent = parent
        self.santa = santa
        self.atnas = atnas

    def get_combinations(self) -> dict[str, str]:
        combinations: dict[str, str] = dict()
        self.__add_combinations(combinations)
        return combinations

    def __add_combinations(self, combinations: dict[str, str]):
        # filter out root node
        if self.santa is not None:
            combinations[self.santa] = self.atnas
            if self.parent:
                self.parent.__add_combinations(combinations)


class CombinationTree:
    def __init__(self):
        self.root = CombinationNode(None)
        self.leaf_nodes: list[CombinationNode] = []

    @property
    def num_combinations(self) -> int:
        return len(self.leaf_nodes)

    def get_combinations(self) -> list[dict[str, str]]:
        combinations: list[dict[str, str]] = []

        for leaf in self.leaf_nodes:
            combinations.append(leaf.get_combinations())

        return combinations


class SecretSantaDispatcher:
    def __init__(self, constraints: dict[str, set[str]]):
        self.__constraints = constraints
        self.__santa_list: list[str] = list(constraints.keys())
        self.__combination_tree = CombinationTree()

    def run(self) -> None:
        persons: set[str] = set(self.__constraints.keys())

        self.__find_combinations(
            remaining_anti=persons,
            santa_combinations=dict(),
            curr_santa_idx=0,
            parent_node=self.__combination_tree.root,
        )

    def get_random_sample(self) -> dict[str, str]:
        combinations = self.get_combinations()
        return random.choice(combinations)

    def get_combinations(self) -> list[dict[str, str]]:
        return self.__combination_tree.get_combinations()

    def print_combinations(self) -> None:
        print(f"num combinations: {self.__combination_tree.num_combinations}")
        combinations = self.get_combinations()
        print(combinations)

    def __find_combinations(self,
                            remaining_anti: set[str],
                            santa_combinations: dict[str, str],
                            curr_santa_idx: int,
                            parent_node: CombinationNode,
                            ) -> bool:
        # TODO: improve using dynamic programming

        if not remaining_anti:
            self.__combination_tree.leaf_nodes.append(parent_node)
            return True

        santa = self.__santa_list[curr_santa_idx]
        forbidden_anti = self.__constraints[santa]

        # must not be her/his own santa
        forbidden_anti.add(santa)

        allowed_anti = remaining_anti.difference(forbidden_anti)

        contains_solution: bool = False
        for chosen_atnas in allowed_anti:
            # create combination node
            combination_node = CombinationNode(None, santa, chosen_atnas)

            # add combination
            new_santa_combinations = santa_combinations.copy()
            new_santa_combinations[santa] = chosen_atnas

            if self.__find_combinations(
                    remaining_anti=remaining_anti.difference({chosen_atnas}),
                    santa_combinations=new_santa_combinations,
                    curr_santa_idx=curr_santa_idx + 1,
                    parent_node=combination_node,
            ):
                contains_solution = True
                combination_node.parent = parent_node

        return contains_solution
