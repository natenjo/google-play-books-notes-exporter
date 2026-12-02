"""Invented UI dumps cover the old Android and newer Compose Notes layouts."""
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from backup_playbooks import PACKAGE, parse


def node(parent, *, text='', resource='', bounds='[0,0][1000,800]',
         selected=False, scrollable=False, clickable=False, cls='android.view.View'):
    return ET.SubElement(parent, 'node', {'package': PACKAGE, 'text': text,
        'resource-id': PACKAGE + ':id/' + resource if resource else '',
        'bounds': bounds, 'selected': str(selected).lower(), 'scrollable': str(scrollable).lower(),
        'clickable': str(clickable).lower(), 'class': cls})


class CaptureLayoutsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'screen.xml'

    def save_and_parse(self, root):
        ET.ElementTree(root).write(self.path, encoding='utf-8', xml_declaration=True)
        return parse(self.path)

    def compose(self, *, notes_selected=True, english=False):
        root = ET.Element('hierarchy')
        compose = node(root, cls='androidx.compose.ui.platform.ComposeView')
        node(compose, text='Example Book', bounds='[60,30][800,100]')
        tabbar = node(compose, bounds='[0,100][1000,160]')
        for i, label in enumerate(('Chapters', 'Bookmarks', 'Notes') if english else ('Kapitel', 'Lesezeichen', 'Notizen')):
            tab = node(tabbar, selected=(i == 2 if notes_selected else i == 0), bounds=f'[{i*300},100][{(i+1)*300},160]')
            node(tab, text=label, bounds=f'[{i*300+20},110][{(i+1)*300-20},150]')
        outer = node(compose, scrollable=True, bounds='[0,160][1000,800]')
        listing = node(outer, scrollable=True, bounds='[0,160][1000,800]')
        row = node(listing, clickable=True, bounds='[20,170][980,380]')
        for i, text in enumerate(['Example Chapter', 'Page 7' if english else 'Seite\u00a07', 'Selected passage.', 'My personal comment.']):
            node(row, text=text, bounds=f'[50,{180+i*35}][850,{210+i*35}]')
        menu = node(row, clickable=True, bounds='[900,170][980,250]')
        node(menu, cls='android.widget.Button', bounds='[910,180][970,240]')
        return root, listing

    def test_compose_uses_inner_list_and_preserves_quote_comment_and_labels(self):
        root, _ = self.compose()
        title, listing, rows, _ = self.save_and_parse(root)
        self.assertEqual(title, 'Example Book')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['chapter'], 'Example Chapter')
        self.assertEqual(rows[0]['location'], 'Seite\u00a07')
        self.assertEqual(rows[0]['text'], 'Selected passage.')
        self.assertEqual(rows[0]['fields']['note'], ['My personal comment.'])
        self.assertEqual(listing[0].get('bounds'), '[20,170][980,380]')

    def test_english_compose_notes_screen(self):
        root, _ = self.compose(english=True)
        self.assertEqual(self.save_and_parse(root)[2][0]['location'], 'Page 7')

    def test_other_selected_tab_is_rejected(self):
        root, _ = self.compose(notes_selected=False)
        with self.assertRaisesRegex(ValueError, 'Notes list is not visible'):
            self.save_and_parse(root)

    def test_clipped_row_is_retained_without_guessing_its_fields(self):
        root, listing = self.compose()
        clipped = node(listing, clickable=True, bounds='[20,700][980,800]')
        node(clipped, text='Text with no visible page label', bounds='[50,710][850,790]')
        hidden = node(clipped, text='Offscreen data', bounds='[0,0][0,0]')
        rows = self.save_and_parse(root)[2]
        self.assertEqual(rows[1]['text'], '')
        self.assertEqual(rows[1]['fields'], {'unidentified': ['Text with no visible page label']})

    def test_ambiguous_title_or_list_is_rejected_before_scrolling(self):
        root, _ = self.compose()
        node(root[0], text='Unexpected heading', bounds='[50,0][700,25]')
        with self.assertRaisesRegex(ValueError, 'book title'):
            self.save_and_parse(root)
        root, listing = self.compose()
        other = node(root[0], scrollable=True, bounds='[0,160][1000,800]')
        row = node(other, clickable=True)
        node(row, text='Unexpected second list')
        with self.assertRaisesRegex(ValueError, 'one annotation list'):
            self.save_and_parse(root)

    def test_other_app_is_rejected_even_with_notes_text(self):
        root, _ = self.compose()
        for element in root.iter('node'):
            element.set('package', 'some.other.app')
        with self.assertRaises(ValueError):
            self.save_and_parse(root)

    def test_old_resource_id_layout_still_exports_the_same_fields(self):
        root = ET.Element('hierarchy')
        toolbar = node(root, resource='toolbar')
        node(toolbar, text='Old Example Book')
        listing = node(root, resource='notes_list_view', scrollable=True)
        row = node(listing, clickable=True)
        for resource, text in [('title', 'Old Chapter'), ('subtitle_1', 'auf Seite 9'),
                               ('snippet', 'Original quote.'), ('note', 'Original comment.')]:
            node(row, text=text, resource=resource)
        title, _, rows, _ = self.save_and_parse(root)
        self.assertEqual(title, 'Old Example Book')
        self.assertEqual(rows[0]['text'], 'Original quote.')
        self.assertEqual(rows[0]['fields']['note'], ['Original comment.'])


if __name__ == '__main__':
    unittest.main()
