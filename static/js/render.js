/* 渲染层：只负责按快照重绘，不参与任何判定 */
const FW = 1600, FH = 1000;
const TEAM_COLORS = ['#4a9eff', '#ff6b6b', '#6fcf97', '#f2c94c', '#bb6bd9', '#56ccf2'];

const Render = (function () {
  let cv, ctx, W = 0, H = 0, s = 1, ox = 0, oy = 0, dpr = 1;

  function resolve() {
    dpr = window.devicePixelRatio || 1;
    const r = cv.getBoundingClientRect();
    W = Math.max(1, r.width); H = Math.max(1, r.height);
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    s = Math.min(W / FW, H / FH);
    ox = (W - FW * s) / 2;
    oy = (H - FH * s) / 2 - 10;
  }

  function octPts(inset) {
    const pad = 70 + inset, ch = 300 + inset * 1.8;
    const Wf = FW, Hf = FH;
    return [
      [pad, ch - pad], [ch - pad, pad], [Wf - ch + pad, pad], [Wf - pad, ch - Wf + pad],
      [Wf - pad, Hf - ch + pad], [Wf - ch + pad, Hf - pad], [ch - pad, Hf - pad], [pad, Hf - ch + pad],
    ];
  }

  function octPath(c, inset) {
    const pts = octPts(inset);
    c.beginPath();
    pts.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1]));
    c.closePath();
  }

  function tracePts(c, pts) {
    pts.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1]));
    c.closePath();
  }

  /* 毒圈：把“即将变成不可行走”的区域涂红，内圈用脉动描边 */
  function drawStorm(c, inset, t) {
    if (!(inset > 0.5)) return;
    const outer = octPts(8), inner = octPts(inset);
    c.save();
    c.beginPath();
    tracePts(c, outer);
    tracePts(c, inner);
    c.fillStyle = 'rgba(255,48,48,.17)';
    c.fill('evenodd');

    c.beginPath();
    tracePts(c, inner);
    c.strokeStyle = 'rgba(255,86,70,' + (0.55 + 0.3 * Math.sin(t / 150)) + ')';
    c.lineWidth = 6;
    c.shadowColor = 'rgba(255,60,40,.95)';
    c.shadowBlur = 26;
    c.stroke();
    c.restore();
  }

  function roundRect(c, x, y, w, h, r) {
    c.beginPath();
    c.moveTo(x + r, y);
    c.arcTo(x + w, y, x + w, y + h, r);
    c.arcTo(x + w, y + h, x, y + h, r);
    c.arcTo(x, y + h, x, y, r);
    c.arcTo(x, y, x + w, y, r);
    c.closePath();
  }

  function drawArena(c, t, inset) {
    // 熔岩外圈
    c.save();
    octPath(c, 26);
    c.shadowColor = 'rgba(255,110,40,.85)';
    c.shadowBlur = 55 + Math.sin(t / 380) * 14;
    c.fillStyle = '#3a1608';
    c.fill();
    c.restore();

    c.save();
    octPath(c, 26);
    const lg = c.createLinearGradient(0, 0, FW, FH);
    lg.addColorStop(0, 'rgba(255,138,52,.55)');
    lg.addColorStop(.5, 'rgba(255,86,28,.32)');
    lg.addColorStop(1, 'rgba(255,150,70,.5)');
    c.fillStyle = lg;
    c.fill();
    c.restore();

    // 地面
    octPath(c, 8);
    const rg = c.createRadialGradient(FW / 2, FH / 2, 80, FW / 2, FH / 2, FW * 0.62);
    rg.addColorStop(0, '#2b2f36');
    rg.addColorStop(1, '#1c2027');
    c.fillStyle = rg;
    c.fill();

    // 地砖
    c.save();
    octPath(c, 8);
    c.clip();
    c.strokeStyle = 'rgba(255,255,255,.035)';
    c.lineWidth = 2;
    for (let x = 0; x <= FW; x += 80) { c.beginPath(); c.moveTo(x, 0); c.lineTo(x, FH); c.stroke(); }
    for (let y = 0; y <= FH; y += 80) { c.beginPath(); c.moveTo(0, y); c.lineTo(FW, y); c.stroke(); }
    // 中线
    c.strokeStyle = 'rgba(255,255,255,.05)';
    c.beginPath(); c.arc(FW / 2, FH / 2, 210, 0, Math.PI * 2); c.stroke();
    c.beginPath(); c.moveTo(FW / 2, 0); c.lineTo(FW / 2, FH); c.stroke();
    c.restore();

    // 内缘
    octPath(c, 8);
    c.lineWidth = 5;
    c.strokeStyle = 'rgba(255,140,60,.55)';
    c.stroke();
    octPath(c, 8);
    c.lineWidth = 16;
    c.strokeStyle = 'rgba(255,110,40,.10)';
    c.stroke();

    drawStorm(c, inset, t);
  }

  function drawBox(c, b, t) {
    const gold = b.kind === 'gold';
    const h = gold ? 22 : 17;
    const x = b.x, y = b.y;
    c.save();
    c.translate(x, y);
    c.fillStyle = 'rgba(0,0,0,.35)';
    c.beginPath(); c.ellipse(0, h * 0.9, gold ? 26 : 20, 7, 0, 0, 7); c.fill();

    if (gold) {
      const pulse = 0.55 + 0.45 * Math.sin(t / 220);
      c.shadowColor = 'rgba(255,214,90,' + pulse + ')';
      c.shadowBlur = 30;
      c.fillStyle = '#8a6512';
      roundRect(c, -h, -h, h * 2, h * 2, 5); c.fill();
      c.shadowBlur = 0;
      c.strokeStyle = '#ffd166'; c.lineWidth = 3; c.stroke();
      c.fillStyle = '#ffe9a8';
      c.font = '700 22px "Microsoft YaHei",sans-serif';
      c.textAlign = 'center';
      c.fillText('★', 0, 8);
      // 四角钉子
      c.fillStyle = 'rgba(255,233,168,.9)';
      [[-h + 4, -h + 4], [h - 4, -h + 4], [-h + 4, h - 4], [h - 4, h - 4]].forEach(p => {
        c.beginPath(); c.arc(p[0], p[1], 2, 0, 7); c.fill();
      });
    } else if (b.hp >= 2) {
      c.fillStyle = '#7a5227';
      roundRect(c, -h, -h, h * 2, h * 2, 4); c.fill();
      c.strokeStyle = '#a8742f'; c.lineWidth = 2; c.stroke();
      c.strokeStyle = 'rgba(255,214,140,.55)'; c.lineWidth = 2;
      c.beginPath(); c.moveTo(-h + 3, -h + 3); c.lineTo(h - 3, h - 3); c.stroke();
      c.beginPath(); c.moveTo(h - 3, -h + 3); c.lineTo(-h + 3, h - 3); c.stroke();
    } else {
      c.fillStyle = '#5d3d1c';
      roundRect(c, -h + 2, -h + 3, h * 2 - 4, h * 2 - 5, 4); c.fill();
      c.strokeStyle = '#8d5f26'; c.lineWidth = 2; c.stroke();
      c.strokeStyle = 'rgba(255,180,90,.5)'; c.lineWidth = 2;
      c.beginPath(); c.moveTo(-8, -12); c.lineTo(-2, -4); c.lineTo(-9, 0); c.stroke();
    }
    c.restore();
  }

  function drawDrop(c, d, t) {
    c.save();
    c.translate(d.x, d.y);
    const pulse = 1 + Math.sin(t / 260 + d.id) * 0.08;
    c.scale(pulse, pulse);
    if (d.kind === 'epic') {
      c.shadowColor = 'rgba(255,107,214,.95)'; c.shadowBlur = 34;
      c.strokeStyle = '#ff6bd6'; c.lineWidth = 8; c.lineCap = 'round';
      c.beginPath(); c.moveTo(-15, 15); c.lineTo(15, -15); c.stroke();
      c.strokeStyle = '#ffd6f5'; c.lineWidth = 3;
      c.beginPath(); c.moveTo(-13, 13); c.lineTo(13, -13); c.stroke();
      c.strokeStyle = '#ff6bd6'; c.lineWidth = 5;
      c.beginPath(); c.moveTo(-15, -15); c.lineTo(15, 15); c.stroke();
    } else if (d.kind === 'weapon') {
      c.shadowColor = 'rgba(255,200,90,.9)'; c.shadowBlur = 22;
      c.strokeStyle = '#ffcf5c'; c.lineWidth = 6; c.lineCap = 'round';
      c.beginPath(); c.moveTo(-12, 12); c.lineTo(12, -12); c.stroke();
      c.strokeStyle = '#ffe9b0'; c.lineWidth = 2;
      c.beginPath(); c.moveTo(-11, 11); c.lineTo(11, -11); c.stroke();
    } else {
      c.shadowColor = 'rgba(110,240,160,.9)'; c.shadowBlur = 22;
      c.fillStyle = '#3ad07a';
      roundRect(c, -13, -13, 26, 26, 7); c.fill();
      c.fillStyle = '#04220f';
      c.fillRect(-3, -8, 6, 16); c.fillRect(-8, -3, 16, 6);
    }
    c.restore();
  }

  function drawPlayer(c, p, dx, dy, t, isMe) {
    const col = TEAM_COLORS[(+p.team - 1) % 6] || '#888';
    c.save();
    c.translate(dx, dy);

    c.fillStyle = 'rgba(0,0,0,.4)';
    c.beginPath(); c.ellipse(0, 15, 19, 7, 0, 0, 7); c.fill();

    if (!p.alive) {
      c.fillStyle = 'rgba(90,100,115,.55)';
      c.beginPath(); c.ellipse(0, 4, 22, 11, 0, 0, 7); c.fill();
      c.strokeStyle = 'rgba(180,190,205,.5)'; c.lineWidth = 2;
      c.beginPath(); c.moveTo(-6, -1); c.lineTo(6, 9); c.moveTo(6, -1); c.lineTo(-6, 9); c.stroke();
      c.restore();
      return;
    }

    if (p.prot) {
      c.strokeStyle = 'rgba(120,220,255,.85)';
      c.lineWidth = 2.5;
      c.setLineDash([7, 7]);
      c.beginPath(); c.arc(0, 0, 29, 0, 7); c.stroke();
      c.setLineDash([]);
    }

    // 身体
    c.fillStyle = col;
    c.shadowColor = col; c.shadowBlur = isMe ? 18 : 8;
    roundRect(c, -11, -4, 22, 26, 8); c.fill();
    c.shadowBlur = 0;

    // 头
    c.fillStyle = '#f0cfae';
    c.beginPath(); c.arc(0, -15, 9.5, 0, 7); c.fill();
    c.strokeStyle = 'rgba(0,0,0,.25)'; c.lineWidth = 1.5; c.stroke();

    // 朝向
    const fx = p.fx || 0, fy = p.fy || -1;
    c.fillStyle = 'rgba(255,255,255,.92)';
    c.beginPath();
    c.moveTo(fx * 24, fy * 24);
    c.lineTo(fx * 14 - fy * 6, fy * 14 + fx * 6);
    c.lineTo(fx * 14 + fy * 6, fy * 14 - fx * 6);
    c.closePath(); c.fill();

    // 武器
    if (p.armed) {
      const wc = p.weapon === 'epic' ? '#ff6bd6' : '#ffcf5c';
      c.strokeStyle = wc; c.lineWidth = p.weapon === 'epic' ? 6 : 4; c.lineCap = 'round';
      if (p.weapon === 'epic') { c.shadowColor = 'rgba(255,107,214,.9)'; c.shadowBlur = 14; }
      c.beginPath(); c.moveTo(16, 2); c.lineTo(25, -22); c.stroke();
      c.shadowBlur = 0;
    }

    // 血条
    const w = 46, ratio = Math.max(0, Math.min(1, p.hp / p.max));
    c.fillStyle = 'rgba(0,0,0,.55)';
    roundRect(c, -w / 2, -46, w, 6, 3); c.fill();
    c.fillStyle = ratio > 0.55 ? '#5fe08a' : ratio > 0.25 ? '#f2c94c' : '#ff6b6b';
    roundRect(c, -w / 2, -46, w * ratio, 6, 3); c.fill();

    // 名字
    c.font = '600 16px "Microsoft YaHei",sans-serif';
    c.textAlign = 'center';
    c.fillStyle = isMe ? '#fff' : 'rgba(226,236,247,.9)';
    c.shadowColor = 'rgba(0,0,0,.9)'; c.shadowBlur = 6;
    c.fillText(p.name, 0, -52);
    c.shadowBlur = 0;

    // 连杀标记
    if (p.streak >= 2) {
      c.font = '700 14px "Microsoft YaHei",sans-serif';
      c.fillStyle = '#ffd166';
      c.shadowColor = 'rgba(0,0,0,.9)'; c.shadowBlur = 6;
      c.fillText('×' + p.streak, 0, -68);
      c.shadowBlur = 0;
    }

    if (isMe) {
      c.strokeStyle = 'rgba(255,255,255,.5)'; c.lineWidth = 1.5;
      c.beginPath(); c.arc(0, 0, 33, 0, 7); c.stroke();
    }
    c.restore();
  }

  function drawFx(c, fx) {
    fx.forEach(f => {
      const k = f.life / f.max;
      c.globalAlpha = Math.max(0, k);
      c.font = '700 ' + (f.big ? 26 : 20) + 'px "Microsoft YaHei",sans-serif';
      c.textAlign = 'center';
      c.fillStyle = f.color || '#fff';
      c.shadowColor = 'rgba(0,0,0,.9)'; c.shadowBlur = 8;
      c.fillText(f.text, f.x, f.y - (1 - k) * 42);
      c.shadowBlur = 0;
      c.globalAlpha = 1;
    });
  }

  return {
    init(canvas) {
      cv = canvas; ctx = cv.getContext('2d');
      resolve();
      window.addEventListener('resize', resolve);
    },
    resize: resolve,
    draw(snap, fx, myId, smooth) {
      const t = performance.now();
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = '#06080b';
      ctx.fillRect(0, 0, W, H);

      // 背景辉光
      const bg = ctx.createRadialGradient(W / 2, H / 2, 60, W / 2, H / 2, Math.max(W, H) * .75);
      bg.addColorStop(0, 'rgba(30,40,54,.55)');
      bg.addColorStop(1, 'rgba(6,8,11,0)');
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, W, H);

      ctx.save();
      ctx.translate(ox, oy);
      ctx.scale(s, s);

      const storm = (snap.storm && snap.storm.inset) || 0;
      drawArena(ctx, t, storm);
      (snap.boxes || []).forEach(b => drawBox(ctx, b, t));
      (snap.drops || []).forEach(d => drawDrop(ctx, d, t));

      const list = (snap.players || []).slice().sort((a, b) => {
        const ay = smooth[a.id] ? smooth[a.id].y : a.y;
        const by = smooth[b.id] ? smooth[b.id].y : b.y;
        return ay - by;
      });
      list.forEach(p => {
        const sp = smooth[p.id] || { x: p.x, y: p.y };
        drawPlayer(ctx, p, sp.x, sp.y, t, p.id === myId);
      });

      drawFx(ctx, fx);
      ctx.restore();
    },
    toScreen(x, y) {
      return { x: ox + x * s, y: oy + y * s };
    }
  };
})();