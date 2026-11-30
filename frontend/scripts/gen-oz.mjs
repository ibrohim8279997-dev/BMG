// Regenerates src/i18n/oz.json (Uzbek Cyrillic) from uz.json. Run after editing uz.json: node scripts/gen-oz.mjs
import fs from 'node:fs';
import { toOzDict } from '../src/lib/uzcyr.mjs';

const uz = JSON.parse(fs.readFileSync('src/i18n/uz.json', 'utf8'));
fs.writeFileSync('src/i18n/oz.json', JSON.stringify(toOzDict(uz), null, 2) + '\n');
console.log('oz.json:', Object.keys(uz).length, 'keys');
