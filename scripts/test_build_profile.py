#!/usr/bin/env python3
"""Run with: python scripts/test_build_profile.py"""
from __future__ import annotations

import html
import re
import unittest
import xml.etree.ElementTree as ET

from PIL import Image

from build_profile import (
    generate_contact_card,
    BREAKPOINTS,
    THEMES,
    PHONE_WIDTHS,
    RASTER_EMBED_MAX_SIZE,
    ROOT,
    SECTIONS,
    generate_assets,
    project_row,
    project_name,
    wrap_description,
    generate_hero,
    generate_readme,
    generate_status_card,
    load_profile,
    responsive_picture,
    wrap_words,
)


class ProfileRenderingTests(unittest.TestCase):
    def test_each_status_has_its_own_destination_and_text(self):
        profile = load_profile()
        readme = generate_readme(profile)
        self.assertLessEqual(sum(item["compact_width"] for item in profile["status"]), 570)
        for i, item in enumerate(profile["status"]):
            for theme in ("light", "dark"):
                self.assertIn(f"status-{i}-desktop-{theme}.svg", readme)
                for layout in (*BREAKPOINTS, "small"):
                    with self.subTest(i=i, theme=theme, layout=layout):
                        svg = ET.fromstring(generate_status_card(item, i, layout, theme))
                        label, value = svg.findall("{*}text")
                        self.assertEqual(label.text, item["label"])
                        self.assertEqual(value.text, item["value"])
                        arrow = svg.find("{*}path[@class='arrow']")
                        self.assertEqual(arrow is not None, bool(item.get("url")))

    def test_icons_share_an_axis_and_keep_clear_of_titles(self):
        profile = load_profile()
        for mobile in (False, True):
            for theme in ("light", "dark"):
                for section in ("contacts", "featured", "current"):
                    for i, item in enumerate(profile[section]):
                        with self.subTest(section=section, i=i, mobile=mobile, theme=theme):
                            if section == "contacts":
                                svg = ET.fromstring(generate_contact_card(item, mobile, theme))
                                icon = svg.find("{*}rect[@rx='7']")
                                title = svg.find("{*}text[@class='contact-label']")
                                center_y = float(svg.get("height")) / 2
                            else:
                                layout = "mobile" if mobile else "desktop"
                                svg = ET.fromstring(project_row([item], layout, theme, featured=section == "featured")[0])
                                icon, title = svg.find("{*}image"), svg.find("{*}text")
                                self.assertEqual(icon.get("preserveAspectRatio"), "xMidYMid meet")
                                center_y = 32 if mobile else 38
                            x, y, w, h = (float(icon.get(k)) for k in ("x", "y", "width", "height"))
                            self.assertEqual(x + w / 2, 38)
                            self.assertEqual(y + (h - item.get("logo_overhang", 0)) / 2, center_y)
                            self.assertGreaterEqual(x, 0)
                            self.assertLessEqual(x + w + 8, float(title.get("x")))

    def test_all_cards_have_complete_text_and_aligned_rows(self):
        profile = load_profile()
        readme = generate_readme(profile)
        for section, _, columns in SECTIONS:
            for start in range(0, len(profile[section]), columns):
                items = profile[section][start:start + columns]
                for layout in (*BREAKPOINTS, "small"):
                    for theme in THEMES:
                        row = project_row(items, layout, theme, featured=section == "featured")
                        roots = [ET.fromstring(svg) for svg in row]
                        if layout not in PHONE_WIDTHS:
                            self.assertEqual(len({svg.get("height") for svg in roots}), 1)
                            limit = 828 if layout == "desktop" else 570
                            self.assertLessEqual(sum(int(svg.get("width")) for svg in roots), limit)
                        for i, (item, svg) in enumerate(zip(items, roots, strict=True), start):
                            with self.subTest(section=section, layout=layout, theme=theme, i=i):
                                name = project_name(section, item, i)
                                self.assertIn(f"{name}-{layout}-{theme}.svg", readme)
                                texts = [" ".join(span.text for span in text) for text in svg.findall("{*}text")]
                                self.assertEqual(texts, [item[k] for k in ("title", "category", "description")])
                                arrow = svg.find("{*}path[@class='arrow']")
                                self.assertEqual(arrow is not None, bool(item.get("url")))
                                if item.get("url"):
                                    self.assertIn(f'### [{item["title"]}]({item["url"]})', readme)

    def test_picture_defaults_to_small_phone_and_orders_breakpoints(self):
        markup = responsive_picture("current-0", "Project")
        widths = [int(w) for w in re.findall(r"min-width: (\d+)px", markup)]
        self.assertEqual(widths, list(BREAKPOINTS.values()) * 2)
        self.assertIn('<img src="./assets/generated/current-0-small-light.svg"', markup)
        for layout in (*BREAKPOINTS, "small"):
            for theme in THEMES:
                self.assertIn(f'current-0-{layout}-{theme}.svg', markup)

    def test_manual_theme_selection_cannot_discard_the_width_queries(self):
        pair = responsive_picture("hero", "Introduction")
        pictures = re.findall(r"<picture>(.*?)</picture>", pair)
        self.assertEqual(len(pictures), 2)
        for picture, theme, opposite in zip(pictures, ("light", "dark"), ("dark", "light"), strict=True):
            self.assertTrue(picture.startswith(
                f'<source media="(prefers-color-scheme: {opposite})" srcset="./assets/empty.svg">'
            ))
            self.assertEqual(picture.count("prefers-color-scheme"), 1)
            for layout, minimum in BREAKPOINTS.items():
                self.assertIn(f'media="(min-width: {minimum}px)" srcset="./assets/generated/hero-{layout}-{theme}.svg"', picture)
        self.assertEqual(pair.count('alt="Introduction"'), 1)
        self.assertEqual(pair.count('<img src="./assets/empty.svg" alt="">'), 1)
        placeholder = ET.parse(ROOT / "assets/empty.svg").getroot()
        self.assertEqual((placeholder.get("width"), placeholder.get("height")), ("0", "0"))

    def test_picture_only_links_to_a_page_when_a_destination_is_configured(self):
        self.assertNotIn("<a ", responsive_picture("current-0", "Project"))
        url = "https://example.com/?a=b&c=d#section"
        linked = responsive_picture("current-0", 'Project "A"', url, lang="pt-BR")
        self.assertEqual(linked.count("<a "), 1)
        self.assertIn(f'href="{html.escape(url)}"', linked)
        self.assertIn('alt="Project &quot;A&quot;" lang="pt-BR"', linked)

    def test_accessible_text_and_alt_cover_the_profile(self):
        profile = load_profile()
        visual, text = generate_readme(profile).split("</summary>")
        self.assertNotIn('href="#', visual)
        self.assertNotIn('tabindex=', visual)
        for card in profile["featured"] + profile["current"]:
            language = card.get("lang", "en")
            detail = html.escape(card["description"])
            self.assertIn(f'{detail}" lang="{language}"', visual)
            if "lang" in card:
                self.assertIn(f'<p lang="{language}">{detail}</p>', text)
        for field in ("name", "headline", "introduction"):
            self.assertIn(profile["meta"][field], text)
            self.assertIn(html.escape(profile["meta"][field]), visual)
        for group in ("status", "contacts", "featured", "current"):
            for item in profile[group]:
                detail = item.get("description") or item["value"]
                self.assertIn(detail, html.unescape(text))
                self.assertIn(html.escape(detail.replace(" @ ", " at ")), visual)
                if item.get("url"):
                    self.assertIn(f']({item["url"]})', text)
                    self.assertEqual(visual.count(f'href="{html.escape(item["url"])}"'), 1)

    def test_status_and_contact_rows_never_wrap_partway(self):
        profile = load_profile()
        for layout, available in (("compact", 570), ("desktop", 828)):
            widths = [int(ET.fromstring(generate_status_card(item, i, layout, "dark")).get("width"))
                      for i, item in enumerate(profile["status"])]
            self.assertLessEqual(sum(widths), available)
        for layout, available in [("small", 292), ("mobile", 378), ("tablet", 685)]:
            self.assertGreater(PHONE_WIDTHS[layout] * 2, available)

    def test_duplicate_contact_names_are_rejected(self):
        profile = load_profile()
        profile["contacts"].append(profile["contacts"][0])
        with self.assertRaisesRegex(ValueError, "Contact labels"):
            generate_assets(profile)

    def test_duplicate_project_files_are_rejected(self):
        profile = load_profile()
        profile["current"][1]["generated_name"] = profile["current"][0]["generated_name"]
        with self.assertRaisesRegex(ValueError, "Duplicate asset"):
            generate_assets(profile)

    def test_all_variants_are_used_once(self):
        profile = load_profile()
        assets = generate_assets(profile)
        references = re.findall(r'(?:src|srcset)="\./assets/generated/([^"]+)"', generate_readme(profile))
        self.assertCountEqual(references, assets.keys())

    def test_only_changed_images_get_new_addresses(self):
        profile = load_profile()
        before = generate_assets(profile)
        profile["current"][-1]["description"] += " A new sentence."
        after = generate_assets(profile)
        changed = set(before) ^ set(after)
        self.assertTrue(changed)
        self.assertTrue(all("-current-6-" in name for name in changed))
        self.assertTrue(set(before) & set(after))
        self.assertEqual(len(before), len(after))

    def test_mobile_controls_are_big_enough_after_scaling(self):
        profile = load_profile()
        for layout, minimum in [("small", 238), ("mobile", 292), ("tablet", 378)]:
            width = PHONE_WIDTHS[layout]
            scale = min(1, minimum / width)
            cards = [generate_contact_card(item, True, "dark", width=width) for item in profile["contacts"]]
            cards += [generate_status_card(item, i, layout, "dark") for i, item in enumerate(profile["status"])]
            for card in cards:
                svg = ET.fromstring(card)
                self.assertEqual(int(svg.get("width")), width)
                self.assertGreaterEqual(float(svg.get("height")) * scale, 44)

    def test_text_contrast(self):
        def luminance(color):
            channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
            return sum(a * b for a, b in zip(linear, (.2126, .7152, .0722)))
        for theme, colors in THEMES.items():
            for background in ("preview_bg", "card"):
                for foreground in ("text", "muted", "label", "arrow"):
                    dark, light = sorted(luminance(colors[key]) for key in (foreground, background))
                    ratio = (light + .05) / (dark + .05)
                    with self.subTest(theme=theme, background=background, foreground=foreground):
                        self.assertGreaterEqual(ratio, 3 if foreground == "arrow" else 4.5)

    def test_hero_paints_its_own_background_with_a_fixed_palette(self):
        for theme, color in [("light", "#ffffff"), ("dark", "#0d1117")]:
            with self.subTest(theme=theme):
                svg = ET.fromstring(generate_hero(load_profile(), True, theme))
                self.assertEqual(svg[1].tag, "{http://www.w3.org/2000/svg}rect")
                self.assertEqual(svg[1].attrib["class"], "surface")
                self.assertIn(f".surface{{fill:{color}}}", svg[0].text)
                self.assertNotIn("prefers-color-scheme", svg[0].text)

    def test_criptoescape_footprints_extend_below_the_door_without_a_tile(self):
        cards = load_profile()["current"]
        item = next(card for card in cards if card["title"] == "CriptoEscape")
        standard = next(card for card in cards if card["logo_height"] == 44 and not card.get("logo_overhang"))
        with Image.open(ROOT / item["logo"]) as icon:
            self.assertGreater(icon.height, 1.5 * icon.width)
            self.assertEqual(icon.getpixel((0, 0))[3], 0)
            self.assertGreaterEqual(icon.height, 2 * (item["logo_height"] + item["logo_overhang"]))
            self.assertLessEqual(icon.height, RASTER_EMBED_MAX_SIZE)
        for layout in (*BREAKPOINTS, "small"):
            for theme in THEMES:
                svg, peer = map(ET.fromstring, project_row([item, standard], layout, theme, featured=False))
                logo = svg.find("{*}image")
                self.assertIsNone(svg.find("{*}rect[@rx]"))
                self.assertEqual(logo.get("y"), peer.find("{*}image").get("y"))
                self.assertEqual((logo.get("width"), logo.get("height")), ("44", "61"))
                self.assertEqual(logo.get("preserveAspectRatio"), "xMidYMid meet")
                if layout != "desktop":
                    category = svg.findall("{*}text")[1]
                    bottom = float(logo.get("y")) + float(logo.get("height"))
                    self.assertGreaterEqual(float(category.get("y")) - bottom, 15)

    def test_mobile_project_shows_full_description(self):
        profile = load_profile()
        item = {**profile["current"][0], "description": (
            "Building a tool to monitor campus parking availability and help staff review "
            "occupancy across the car park throughout the day."
        )}
        svg = ET.fromstring(project_row([item], "mobile", "light", featured=False)[0])
        descriptions = svg.findall(".//{*}text[@class='ui description-mobile']/{*}tspan")
        self.assertEqual(" ".join(line.text for line in descriptions), item["description"])

    def test_extended_project_description_fits_in_both_layouts_and_themes(self):
        item = next(
            item for item in load_profile()["current"]
            if item.get("generated_name") == "current-salamanca"
        )
        for mobile in (False, True):
            for theme in ("light", "dark"):
                with self.subTest(mobile=mobile, theme=theme):
                    svg = ET.fromstring(project_row([item], "mobile" if mobile else "desktop", theme, featured=False)[0])
                    description_class = "ui description-mobile" if mobile else "ui description"
                    description = svg.find(f".//{{*}}text[@class='{description_class}']")
                    self.assertEqual(" ".join(line.text for line in description), item["description"])
                    image = svg.find("{*}image")
                    self.assertEqual(float(image.attrib["width"]), 44)
                    self.assertEqual(float(image.attrib["height"]), 44)


class WrapWordsTests(unittest.TestCase):
    def test_rebalance_does_not_lose_words(self):
        text = "One two three four"
        self.assertEqual(wrap_description(text, 14), ["One two", "three four"])

    def test_short_text_fits_on_one_line(self):
        lines = wrap_words("Short line.", max_chars=35, max_lines=3)
        self.assertEqual(lines, ["Short line."])

    def test_text_that_exactly_fits_available_lines_is_not_truncated(self):
        # Regression test for the mobile "featured work" card that used to
        # lose its final word ("investigations.") to a silent ellipsis.
        text = "Turning telemetry into actionable intelligence, stronger detections and faster investigations."
        lines = wrap_words(text, max_chars=35, max_lines=3)
        self.assertLessEqual(len(lines), 3)
        self.assertNotIn("…", "".join(lines))
        self.assertTrue(" ".join(lines).endswith("investigations."))

    def test_overflowing_text_is_truncated_with_single_ellipsis(self):
        text = "One two three four five six seven eight nine ten eleven twelve thirteen fourteen"
        lines = wrap_words(text, max_chars=10, max_lines=2)
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[-1].endswith("…"))
        self.assertEqual(lines[-1].count("…"), 1)

    def test_truncation_does_not_leave_trailing_space_or_period_before_ellipsis(self):
        text = "alpha beta gamma delta epsilon."
        lines = wrap_words(text, max_chars=6, max_lines=1)
        self.assertTrue(lines[-1].endswith("…"))
        self.assertFalse(lines[-1].endswith(" …"))
        self.assertFalse(lines[-1].endswith(". …"))

    def test_single_word_longer_than_max_chars_is_kept_whole(self):
        lines = wrap_words("Supercalifragilisticexpialidocious", max_chars=10, max_lines=3)
        self.assertEqual(lines, ["Supercalifragilisticexpialidocious"])

    def test_empty_string_returns_single_empty_line(self):
        self.assertEqual(wrap_words("", max_chars=35, max_lines=3), [""])

    def test_never_exceeds_max_lines(self):
        text = " ".join(["word"] * 50)
        lines = wrap_words(text, max_chars=10, max_lines=3)
        self.assertLessEqual(len(lines), 3)


if __name__ == "__main__":
    unittest.main()
