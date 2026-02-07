from shop.repositories.kala_repository import KalaRepository


class KalaService:
    def get_common_context(self):
        return {
            "most_sold": KalaRepository.get_most_sold(),
            "instock": KalaRepository.in_stock(),
            "Brands": KalaRepository.brands(),
            "posts": KalaRepository.posts(),
        }
