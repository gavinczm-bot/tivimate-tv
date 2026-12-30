import unittest
from merge import parse, select

def m3u(entries):
    return '#EXTM3U\n' + '\n'.join(entries)

class TestMerge(unittest.TestCase):
    def test_group_and_metadata(self):
        s = m3u(['#EXTINF:-1 tvg-id="mjh-abc-vic" tvg-logo="https://example.org/a,b.png" group-title="old",ABC, Victoria',
                 '#EXTVLCOPT:http-user-agent=ignored', 'https://c.mjh.nz/abc-vic.m3u8'])
        ch = list(select('au', s))[0]
        self.assertIn('group-title="01 Australia - Melbourne"', ch['entry'])
        self.assertIn('ABC, Victoria', ch['entry'])
        self.assertIn('tvg-logo=', ch['entry'])
        self.assertNotIn('EXTVLCOPT', ch['entry'])
    def test_exclude_unknown_mirror(self):
        s = m3u(['#EXTINF:-1 tvg-id="HOYTV.hk@SD",HOY', 'https://hoy.tv.bad.example/a.m3u8'])
        self.assertEqual(list(select('hk', s)), [])
    def test_dedup_and_geo(self):
        s = m3u(['#EXTINF:-1 tvg-id="RTHKTV31.hk@SD",RTHK [Geo-blocked]',
                 'https://rthktv31-live.akamaized.net/a.m3u8'] * 2)
        items = list(select('hk', s))
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]['geo_note'])
    def test_sports_group(self):
        for region, cid, url in [
            ("au", "mjh-7afl-fast", "https://c.mjh.nz/7afl.m3u8"),
            ("au", "mjh-redbull-tv", "https://i.mjh.nz/redbull.m3u8"),
            ("cn", "ShandongTVSportsChannel.cn", "https://live.iqilu.com/sport.m3u8"),
        ]:
            with self.subTest(cid=cid):
                entry = m3u([f'#EXTINF:-1 tvg-id="{cid}",Sports', url])
                ch = list(select(region, entry))[0]
                self.assertEqual(ch["group"], "05 Sports - 体育")
                self.assertIn('group-title="05 Sports - 体育"', ch["entry"])
                self.assertEqual(ch["region"], region)
    def test_invalid_playlist(self):
        with self.assertRaises(ValueError):
            list(parse('<html>error</html>'))

if __name__ == '__main__':
    unittest.main()
