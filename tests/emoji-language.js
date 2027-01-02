// Run with node tests/emoji-language.js from any directory.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const read = file => fs.readFileSync(path.join(__dirname,'..',file),'utf8');
const html=read('auralyrics_v10_engine.html');
const dictionaries=html.match(/const WORD_ICON_MAP = [\s\S]*?const ICON_FORMS = [\s\S]*?\n};/);
assert.ok(dictionaries,'Expected legacy dictionaries in the engine');
const env=vm.createContext({});
for(const file of ['studio/symbols.js','studio/emoji/phosphor.js','studio/emoji/language.js','studio/emoji/engine.js'])
  vm.runInContext(read(file),env);
vm.runInContext(dictionaries[0],env);
for(const file of ['studio/emoji/art.js','studio/emoji/noto-files.js','studio/emoji/noto.js','studio/emoji/renderer.js'])vm.runInContext(read(file),env);
const night=vm.runInContext(read('studio/emoji/night.js')+'\nNightSymbols',env);
for (const [key,tokens] of Object.entries({
  user:'you your Sen SENİ',brain:'head know aklımda',sleep:'sleep Uykumu',
  'x-circle':'losing kaybettim',target:'point hedef',hourglass:'die ölüm',jewel:'earrings küpeler',lost:'lost kayboldum'
})){
  for(const token of tokens.split(' '))assert.equal(night.resolve(token+'!',null)?.key,key);
  assert.ok(night.markup(key).includes('data-glyph="'+key+'"'));
}
for(const token of ['should','her','that','pointless','younger'])assert.equal(night.resolve(token,null),null);
const {analyze,formCount}=env.AuraEmoji;
assert.deepEqual(Array.from(analyze(['Göz','yaşlarımı']),x=>x?.key),['eyes','cry']);
assert.equal(analyze(['Gözyaşlarım'])[0]?.key,'cry');
assert.equal(analyze(['Göz','göze'])[1]?.key,'eyes');
const {words,nouns,verbs}=env.AuraEmojiLanguage;
const {legacy,icons}=vm.runInContext('({legacy:{...WORD_ICON_MAP,...ICON_FORMS},icons:{...PHOSPHOR,...LYRIC_SYMBOLS}})',env);
const keys=new Set([...Object.keys(words),...Object.keys(nouns),...Object.keys(verbs),...Object.values(legacy)]);
for(const key of keys) assert.ok(icons[key],key+' SVG missing');
const motionNames=new Set();
for(const key of keys){
  const markup=env.AuraSymbols.markup({key,strong:true});
  assert.ok(markup.includes('data-motion="')&&markup.includes('<svg'),key);
  assert.ok(markup.includes('class="noto"'),key);
  for(const m of markup.matchAll(/"(studio\/emoji\/noto\/[a-f0-9]+\.(?:svg|webp))"/g))
    assert.ok(fs.existsSync(path.join(__dirname,'..',m[1])),m[1]);
  motionNames.add(env.AuraSymbols.motion(key));
}
console.log('Motion groups:',motionNames.size);
assert.ok(formCount>5000);
const samples={
  'hand-waving':'gideceğim gideceksin gideceğiz',
  'arrow-bend-left-up':'geleceğim döneceksin',
  'police-car':'karakolluk polisler',
  'piano-keys':'piyanom piano',
  'wall':'duvarların walls',
  'battery-empty':'yorgunum exhausted',
  eyes:'gözlerimden gözlerimizde gözlerinde',
  road:'sokakları yollarda yolumun',
  fire:'ateşimiz ateşinden yanıyo’ yandım FIRE',
  moon:'gecelerde dreams',
  rain:'yağmurda yağmurdan',
  nightcity:"şehirde şehrimizde İstanbul’da",
  moneywings:'param paramız paralarımdan',
  heart:'kalbimsin kalbimizde seviyorum sevgilimin',
  skull:'ölümü',
  alarm:'saatim',
  sparkles:'IŞIK ışığımız ışıklarımı',
  'chat-circle-dots':"DM'ime"
};
for(const [key,forms] of Object.entries(samples)){
  for(const token of forms.split(' '))assert.equal(analyze([token])[0]?.key,key,token);
}
for(const text of ['start firefly heartbeatx darknesses platform caregiver keyboard', 'ben sen o biz şu gibi bir daha', 'sevmiyorum sevmem sevmedim beklemiyorum görmüyorum', 'not happy', 'mutlu değil', 'I can do it', 'sonunda başaramadım', 'gül yüz yaz ay', 'keşke yine olmasaydın']){
  assert.ok(analyze(text.split(' ')).every(x=>!x),text);
}
for(const [text,index,key] of [
  ['Keşke yine burada olsaydın',0,'broken'],['Sonunda başardım',1,'trophy'],
  ['gül bana',0,'smile'],['kırmızı gül',1,'rose'],['yaz bana',0,'pen'],
  ['bana bir gül ver',2,'rose'],['bu mektubu yaz',2,'pen'],
  ['bu yaz',1,'sun'],['denizde yüz',1,'person-simple-swim'],['üç ay',1,'calendar']
]){
  const tokens=text.split(' ');
  const result=analyze(tokens);
  assert.equal(result.length,tokens.length);
  assert.equal(result[index]?.key,key,text);
  assert.ok(result[index].context && icons[key]);
  assert.equal(result.filter(v=>v?.context).length,1);
}
assert.equal(analyze('Keşke kalbim burada olsaydın'.split(' ')).filter(v=>v?.context).length,0);
console.log('PASS',formCount,'generated/explicit forms,',keys.size,'dictionary keys checked against SVG assets');
