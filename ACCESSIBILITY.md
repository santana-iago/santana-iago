# Accessibility

The profile shows one image per card. The light and dark pictures share one text alternative with the project name, category and description. The second picture is decorative so screen readers do not repeat the card. The Brazilian Portuguese card uses `lang="pt-BR"`. Only cards with a destination are links. The image and text versions use the same URL, including the email address.

**Accessible text version** opens with Enter or Space. It includes the introduction, status, contact links and all projects as selectable text with headings. Use it for text resizing, copying or reading without images. An SVG scales as a unit when zoomed.

## Checks

Run the tests in [INSTALL.md](INSTALL.md) after editing the content. They compare each rendered project against its source, check contrast for text and link arrows, and verify card alignment and minimum control height. The validator checks that each generated image has exactly one reference.

On GitHub, check both color schemes and use Tab to move through the real links and the text disclosure. Check just below and above each width in `BREAKPOINTS`, including GitHub’s own sidebar change at 768 pixels. Verify that titles, labels, logos and arrows stay apart. Tests in a browser do not replace a screen reader session or testing in the native GitHub apps.
