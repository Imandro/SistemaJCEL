import json
import os

class I18n:
    def __init__(self, locale: str = "es"):
        self.locale = locale
        self.translations = {}
        self._load_translations()

    def _load_translations(self):
        # We enforce Spanish for this project
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        i18n_path = os.path.join(base_dir, "i18n", "es.json")
        try:
            with open(i18n_path, "r", encoding="utf-8") as f:
                self.translations = json.load(f)
        except Exception as e:
            print(f"Error loading translations: {e}")
            self.translations = {}

    def t(self, key: str, default: str = "") -> str:
        return self.translations.get(key, default or key)

# Global instance for easy access
i18n = I18n()
def t(key: str, default: str = "") -> str:
    return i18n.t(key, default)
