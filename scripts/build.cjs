// Offline rebuild. Always stage output so editing a generator can't publish a change.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');

const root = path.resolve(__dirname, '..');
const out = path.join(root, 'build/generated');
fs.mkdirSync(out, {recursive:true});
const guide = require('../data/fieldmark.json');
const sources = require('../data/fieldmark-identification-sources.json');
assert.deepEqual(sources.species.map(b=>b.id),guide.map(b=>b.id),'Check the identification references');
assert.equal(guide.length,696);
const guideIds = new Set(guide.map(b=>b.id));
assert.equal(guideIds.size,guide.length);
for (const [i,b] of guide.entries()) {
  assert.equal(b.i,i,b.name);
  assert.equal(b.notes.length,5,b.name);
  assert.equal(b.photos.length,4,b.name);
  for (const [id,author,license,url] of b.photos) {
    assert(id && author && license,'Missing photo metadata for '+b.name);
    if (url) assert(url.startsWith('https://inaturalist-open-data.s3.amazonaws.com/photos/'+id+'/'),url);
    else assert(fs.existsSync(path.join(root,'dist/photos',id+'.webp')),b.name+' missing local photo '+id);
  }
}
const catalog='const birds=[\n'+guide.map(b=>JSON.stringify(b)).join(',\n')+'\n];\n';
fs.writeFileSync(path.join(out,'birds.js'),catalog);
if(process.argv.includes('--check')){
  assert(fs.readFileSync(path.join(root,'dist/birds.js'),'utf8')===catalog,'Stale dist/birds.js');
}
console.log('Checked',guide.length,'species and staged build/generated/birds.js');
