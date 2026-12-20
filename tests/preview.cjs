// Exercise the offline player's controls without a browser or the desktop.
const fs = require('node:fs')
const vm = require('node:vm')
const assert = require('node:assert/strict')
const html = fs.readFileSync('previews/motion.html', 'utf8')
const code = html.split('<script>')[1].split('</script>')[0]
const select = {selectedIndex: 0, options: [], add(o) { this.options.push(o) }}
const video = {
  play() { this.paused = false; return Promise.resolve() },
  getAttribute(key) { return this[key] },
  pause() { this.paused = true },
  duration: 12
}
const glow = {
  naturalWidth: 480,
  animate(frames, duration) {
    assert.equal(duration, 950)
    this.peak = frames[1].opacity
    return {cancel: () => { this.peak = 0 }}
  }
}
const control = () => ({setAttribute(k, v) { this[k] = v }})
const nodes = {select, video, img: {}, small: {}, '#next': {}, '#glow': glow, '#hint': {},
  '#pulse': {}, '#strength': {}, '#reduce': control(), '#guide strong': {}, '#guide span': {}}
const buttons = [0, .5, 1].map(speed => ({dataset: {speed}, ...control()}))
const document = {
  querySelector: key => nodes[key], querySelectorAll: () => buttons,
  documentElement: {style: {setProperty() {}}},
  addEventListener(event, fn) { this[event] = fn }
}
const motion = {matches: true}
vm.runInNewContext(code, {document, Option: class {}, matchMedia: () => motion,
  getComputedStyle: () => ({opacity: 0})})
const loops = JSON.parse(fs.readFileSync('docs/wallpapers/motion_manifest.json')).loops

async function test() {
  assert(video.paused && nodes['#pulse'].disabled)
  await nodes['#reduce'].onclick()
  const seen = new Set()
  for (const option of select.options) {
    await buttons[1].onclick()
    const name = glow.src.split('/').pop().split('.')[0]
    assert(fs.existsSync('previews/' + glow.src))
    assert.deepEqual(fs.readFileSync('previews/' + video.src), fs.readFileSync(loops[name].output))
    assert.deepEqual(fs.readFileSync('previews/' + nodes.img.src), fs.readFileSync(loops[name].still))
    seen.add(name)
    for (const gain of [0.55, 1, 1.6]) {
      nodes['#strength'].value = gain
      nodes['#pulse'].onclick()
      assert.equal(glow.peak, .43 * gain)
    }
    document.hidden = true
    await document.visibilitychange()
    assert(video.paused && video.hidden && glow.peak === 0)
    document.hidden = false
    await document.visibilitychange()
    assert(!video.paused && video.playbackRate === .5)
    await buttons[0].onclick()
    assert(video.paused && video.hidden)
    nodes['#next'].onclick()
  }
  assert.equal(seen.size, 9)
  assert.equal(select.selectedIndex, 0)
  await buttons[2].onclick()
  await motion.onchange()
  assert(video.paused && nodes['#pulse'].disabled)
  console.log('Verified 9 media pairs, typing strengths, reduced motion and hidden playback')
}
test().catch(error => { console.error(error); process.exitCode = 1 })
