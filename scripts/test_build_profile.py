#!/usr/bin/env python3
"""Run with: python scripts/test_build_profile.py"""
from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from build_profile import (
    compact_project_row,
    generate_contact_card,
    generate_current_card,
    generate_featured_card,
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
        self.assertLessEqual(sum(item["compact_width"] for item in profile["status"]), 590)
        for i, item in enumerate(profile["status"]):
            for theme in ("light", "dark"):
                marker = f"#gh-{theme}-mode-only"
                source = f"status-{i}-desktop-{theme}.svg{marker}"
                anchor = readme[:readme.index(source)].rsplit("<a ", 1)[1].split(">")[0]
                self.assertIn(f'href="{item.get("url", "")}{marker}"', anchor)
                self.assertEqual('tabindex="-1"' in anchor, not item.get("url"))
                for layout in ("desktop", "compact", "mobile"):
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
                                label = "ui contact-value-mobile" if mobile else "contact-label"
                                title = svg.find(f"{{*}}text[@class='{label}']")
                                center_y = float(svg.get("height")) / 2
                            else:
                                if section == "featured":
                                    svg = ET.fromstring(generate_featured_card(item, i, mobile, theme))
                                else:
                                    svg = ET.fromstring(generate_current_card(item, mobile, theme))
                                icon, title = svg.find("{*}image"), svg.find("{*}text")
                                self.assertEqual(icon.get("preserveAspectRatio"), "xMidYMid meet")
                                center_y = 32 if mobile else 38
                            x, y, w, h = (float(icon.get(k)) for k in ("x", "y", "width", "height"))
                            self.assertEqual(x + w / 2, 20 if mobile and section == "contacts" else 38)
                            self.assertEqual(y + h / 2, center_y)
                            self.assertGreaterEqual(x, 0)
                            self.assertLessEqual(x + w + 8, float(title.get("x")))

    def test_compact_rows_fit_the_smallest_desktop_column(self):
        profile = load_profile()
        readme = generate_readme(profile)
        for section, size in (("featured", 3), ("current", 2)):
            for start in range(0, len(profile[section]), size):
                items = profile[section][start:start + size]
                for theme in ("dark", "light"):
                    cards = compact_project_row(items, theme, featured=section == "featured")
                    roots = [ET.fromstring(svg) for svg in cards]
                    self.assertLessEqual(sum(int(svg.get("width")) for svg in roots), 590)
                    self.assertEqual(len(set(svg.get("height") for svg in roots)), 1)
                    for i, (item, svg) in enumerate(zip(items, roots, strict=True), start):
                        name = item.get("generated_name", f"featured-card-{i}")
                        self.assertIn(f"{name}-compact-{theme}.svg", readme)
                        self.assertIn(item["description"], " ".join(t.text for t in svg.findall(".//{*}tspan")))
                        self.assertEqual(svg.find("{*}path[@class='arrow']") is not None, bool(item.get("url")))

    def test_mobile_contacts_fit_side_by_side_and_remain_tappable(self):
        cards = [ET.fromstring(generate_contact_card(item, True, "dark"))
                 for item in load_profile()["contacts"]]
        self.assertLessEqual(sum(int(card.get("width")) for card in cards) + 8, 238)
        for card in cards:
            self.assertGreaterEqual(int(card.get("height")), 44)

    def test_text_version_covers_the_whole_profile(self):
        profile = load_profile()
        text = generate_readme(profile).split("</summary>", 1)[1]
        for field in ("name", "headline", "introduction"):
            self.assertIn(profile["meta"][field], text)
        for item in profile["status"] + profile["contacts"]:
            self.assertIn(item["value"], text)
        for item in profile["featured"] + profile["current"]:
            self.assertIn(item["description"], text)
            for course in item.get("courses", []):
                self.assertIn(course, text)
        for item in profile["featured"] + profile["current"] + profile["contacts"]:
            if item.get("url"):
                self.assertIn(f']({item["url"]})', text)

    def test_featured_links_and_subtitles_match_the_accessible_readme(self):
        profile = load_profile()
        readme = generate_readme(profile)
        for i, item in enumerate(profile["featured"]):
            if item.get("url"):
                self.assertIn(f'### [{item["title"]}]({item["url"]})', readme)
            for mobile in (False, True):
                for theme in ("light", "dark"):
                    with self.subTest(i=i, mobile=mobile, theme=theme):
                        svg = ET.fromstring(generate_featured_card(item, i, mobile, theme))
                        arrow = svg.find("{*}path[@class='arrow']")
                        self.assertEqual(arrow is not None, bool(item.get("url")))
                        category = "category-mobile" if mobile else "category"
                        spans = svg.findall(f"{{*}}text[@class='{category}']/{{*}}tspan")
                        self.assertEqual([span.text for span in spans], [item["category"]])

    def test_picture_defaults_to_mobile_without_a_matching_source(self):
        for url in (
            None,
            "https://example.com/project",
        ):
            markup = responsive_picture("current-0", "Project", url)
            for theme in ("light", "dark"):
                with self.subTest(url=url, theme=theme):
                    marker = f"#gh-{theme}-mode-only"
                    self.assertRegex(markup, rf'<img\s+src="[^"]+-mobile-{theme}\.svg{marker}"')
                    self.assertRegex(markup, rf'<source\s+media="\(min-width: \d+px\)" srcset="[^"]+-desktop-{theme}\.svg{marker}"')

    def test_picture_only_links_to_a_page_when_a_destination_is_configured(self):
        decorative = responsive_picture("current-0", "Project")
        linked = responsive_picture("current-0", "Project", "https://example.com/project")
        for theme in ("light", "dark"):
            with self.subTest(theme=theme):
                marker = f"#gh-{theme}-mode-only"
                self.assertIn(f'<a href="{marker}" tabindex="-1"><picture>', decorative)
                self.assertIn(f'<a href="https://example.com/project{marker}"><picture>', linked)

    def test_hero_paints_its_own_background_with_a_fixed_palette(self):
        for theme, color in [("light", "#ffffff"), ("dark", "#0d1117")]:
            with self.subTest(theme=theme):
                svg = ET.fromstring(generate_hero(load_profile(), True, theme))
                self.assertEqual(svg[1].tag, "{http://www.w3.org/2000/svg}rect")
                self.assertEqual(svg[1].attrib["class"], "surface")
                self.assertIn(f".surface{{fill:{color}}}", svg[0].text)
                self.assertNotIn("prefers-color-scheme", svg[0].text)

    def test_mobile_project_shows_full_description(self):
        profile = load_profile()
        item = {**profile["current"][0], "description": (
            "Building a tool to monitor campus parking availability and help staff review "
            "occupancy across the car park throughout the day."
        )}
        svg = ET.fromstring(generate_current_card(item, True, "light"))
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
                    svg = ET.fromstring(generate_current_card(item, mobile, theme))
                    description_class = "ui description-mobile" if mobile else "ui description"
                    description = svg.find(f".//{{*}}text[@class='{description_class}']")
                    self.assertEqual(" ".join(line.text for line in description), item["description"])
                    image = svg.find("{*}image")
                    self.assertEqual(float(image.attrib["width"]), 44)
                    self.assertEqual(float(image.attrib["height"]), 44)


class WrapWordsTests(unittest.TestCase):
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
