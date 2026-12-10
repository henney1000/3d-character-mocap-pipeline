#!/usr/bin/env node
/**
 * Zero-dependency <50ms GLB Character & Animation Contract Validator.
 *
 * Checks GLB magic/JSON header, required rig bones, canonical animation clip names,
 * Blender suffix leaks (_Armature / .001), duplicate clips, active rotation channels
 * per clip (catches Euler export bugs), and minimum clip duration.
 *
 * Usage:
 *   node scripts/validate_glb_contract.js <file.glb | directory> \
 *     [--clips Idle,Walk,Attack,Hit,Die] \
 *     [--bones pelvis,hand_r,hand_l] \
 *     [--min-rot-bones 6] \
 *     [--min-duration 0.15] \
 *     [--strict-clips]
 */

'use strict';

const fs = require('node:fs');
const path = require('node:path');

function parseArgs(argv) {
  const opts = {
    targets: [],
    clips: [],
    bones: [],
    minRotBones: 6,
    minDuration: 0.15,
    strictClips: false,
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--clips') {
      opts.clips = (argv[++i] || '').split(',').map((s) => s.trim()).filter(Boolean);
    } else if (a === '--bones') {
      opts.bones = (argv[++i] || '').split(',').map((s) => s.trim()).filter(Boolean);
    } else if (a === '--min-rot-bones') {
      opts.minRotBones = Number(argv[++i]);
    } else if (a === '--min-duration') {
      opts.minDuration = Number(argv[++i]);
    } else if (a === '--strict-clips') {
      opts.strictClips = true;
    } else if (a === '-h' || a === '--help') {
      console.log('Usage: node validate_glb_contract.js <file.glb|dir> [--clips ...] [--bones ...] [--min-rot-bones 6] [--min-duration 0.15] [--strict-clips]');
      process.exit(0);
    } else {
      opts.targets.push(a);
    }
  }
  return opts;
}

function parseGlbJson(buf, label) {
  if (buf.length < 20) throw new Error(`${label}: GLB truncated (${buf.length} bytes)`);
  if (buf.readUInt32LE(0) !== 0x46546c67) throw new Error(`${label}: invalid GLB magic`);
  const chunkLen = buf.readUInt32LE(12);
  if (buf.readUInt32LE(16) !== 0x4e4f534a) throw new Error(`${label}: first chunk is not JSON`);
  return JSON.parse(buf.subarray(20, 20 + chunkLen).toString('utf8'));
}

function auditGlbFile(filePath, opts) {
  const label = path.basename(filePath);
  const errors = [];
  let gltf;
  try {
    gltf = parseGlbJson(fs.readFileSync(filePath), label);
  } catch (err) {
    return { errors: [err.message], clipCount: 0 };
  }

  const nodeNames = new Set((gltf.nodes || []).map((n) => n.name).filter(Boolean));
  for (const bone of opts.bones) {
    if (!nodeNames.has(bone)) {
      errors.push(`${label}: missing required rig bone "${bone}"`);
    }
  }

  const anims = gltf.animations || [];
  if (anims.length === 0) {
    errors.push(`${label}: contains 0 animation clips`);
    return { errors, clipCount: 0 };
  }

  const byName = new Map();
  for (const anim of anims) {
    const name = anim.name || '(unnamed)';
    if (/(?:_Armature|\.\d{3})$/.test(name)) {
      errors.push(`${label}: clip "${name}" has a Blender suffix leak (_Armature or .001)`);
    }
    if (opts.strictClips && opts.clips.length > 0 && !opts.clips.includes(name)) {
      errors.push(`${label}: unexpected clip "${name}" (not in --clips)`);
      continue;
    }
    if (byName.has(name)) {
      errors.push(`${label}: duplicate clip "${name}"`);
      continue;
    }
    byName.set(name, anim);
  }

  for (const req of opts.clips) {
    if (!byName.has(req)) {
      errors.push(`${label}: missing required clip "${req}"`);
    }
  }

  for (const [name, anim] of byName.entries()) {
    let activeRotChannels = 0;
    let maxDur = 0;
    for (const ch of anim.channels || []) {
      const samp = anim.samplers?.[ch.sampler];
      if (!samp) continue;
      const inAcc = gltf.accessors?.[samp.input];
      const outAcc = gltf.accessors?.[samp.output];
      if (inAcc?.max?.[0] > maxDur) maxDur = inAcc.max[0];
      if (ch.target?.path === 'rotation' && (outAcc?.count || 0) > 2) {
        activeRotChannels++;
      }
    }
    if (activeRotChannels < opts.minRotBones) {
      errors.push(
        `${label}: clip "${name}" has only ${activeRotChannels} active rotation channels (< ${opts.minRotBones}; ensure pose bones use QUATERNION mode before export)`
      );
    }
    if (maxDur < opts.minDuration) {
      errors.push(`${label}: clip "${name}" duration ${maxDur.toFixed(3)}s < ${opts.minDuration}s`);
    }
  }

  return { errors, clipCount: byName.size };
}

function collectGlbFiles(targets) {
  const files = [];
  for (const t of targets) {
    const stat = fs.statSync(t);
    if (stat.isDirectory()) {
      for (const entry of fs.readdirSync(t)) {
        if (entry.toLowerCase().endsWith('.glb')) {
          files.push(path.join(t, entry));
        }
      }
    } else {
      files.push(t);
    }
  }
  return files.sort();
}

if (require.main === module) {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.targets.length === 0) {
    console.error('Error: provide at least one .glb file or directory.');
    process.exit(1);
  }

  const files = collectGlbFiles(opts.targets);
  if (files.length === 0) {
    console.error('Error: no .glb files found in target(s).');
    process.exit(1);
  }

  const allErrors = [];
  let totalClips = 0;
  for (const f of files) {
    const res = auditGlbFile(f, opts);
    allErrors.push(...res.errors);
    totalClips += res.clipCount;
  }

  if (allErrors.length > 0) {
    console.error(`GLB CONTRACT FAILED (${allErrors.length} violation(s)):\n  - ${allErrors.join('\n  - ')}`);
    process.exit(1);
  }

  console.log(`GLB CONTRACT PASSED (${files.length} file(s), ${totalClips} clip(s) verified)`);
}

module.exports = { parseGlbJson, auditGlbFile };
