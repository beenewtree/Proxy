/*
@Description: 长安服务中心 每日签到

长安服务中心微信小程序自动抓取 Token 与每日签到脚本
支持 Quantumult X（自动抓 Token + 定时签到）与青龙面板（Node.js，零第三方依赖）

注意事项：
1. 活动规则仅限中国大陆 IP，请确保 cservice.changan.com.cn 走直连
2. 自然月累计签到满 10 天可获 1 次盲盒抽奖机会（当日有效，过期作废），脚本会在达标时提醒；当月达标后自动休眠跳过签到，且每月 1~20 号宽松期内随机休签以贴近真人作息
3. 青龙（Node.js）模式下会在启动后随机错峰等待 5 分钟 ~ 2.5 小时再执行；JWT 有效期约 29 天，脚本每次执行前会自动调用 refreshToken 校验与续期

[MITM]
hostname = cservice.changan.com.cn

[rewrite_local]
# 长安服务中心 获取 Token
^https:\/\/cservice\.changan\.com\.cn\/serverCenter\/(?:sign\/getSignInfo|login\/refreshToken|crm\/getMemberPoint)$ url script-request-header https://raw.githubusercontent.com/beenewtree/Proxy/main/quantumultx/local/changan_cservice.js

[task_local]
18 8 * * * https://raw.githubusercontent.com/beenewtree/Proxy/main/quantumultx/local/changan_cservice.js, tag=长安服务中心 每日签到, img-url=https://raw.githubusercontent.com/beenewtree/Proxy/main/quantumultx/local/icons/changan_cservice.png, enabled=true
*/

const SCRIPT_NAME = "长安服务中心";
const CK_KEY = "changan_cservice_token";
const BASE_URL = "https://cservice.changan.com.cn/serverCenter";
const DEFAULT_UA =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 27_2_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.81(0x1800512c) NetType/WIFI Language/zh_CN";
const DEFAULT_REFERER = "https://servicewechat.com/wxb999ffb64a870af2/140/page-frame.html";
const MONTHLY_SIGN_TARGET = 10;
const RANDOM_SKIP_RATE = 0.3;
const RANDOM_SKIP_MAX_DAY = 20;
const MIN_BUFFER_DAYS = 5;
const NODE_STARTUP_DELAY_MIN_MS = 5 * 60 * 1000;
const NODE_STARTUP_DELAY_MAX_MS = 150 * 60 * 1000;

function randomInt(min, max) {
  return Math.floor(Math.random() * (max - min + 1)) + min;
}

function isFastDebugMode() {
  return $.isNode() && String(process.env.DEBUG || "") === "1";
}

function formatWaitDuration(ms) {
  if (ms >= 60000) {
    const totalSec = Math.round(ms / 1000);
    const mins = Math.floor(totalSec / 60);
    const secs = totalSec % 60;
    return `${mins} 分 ${secs} 秒`;
  }
  return `${(ms / 1000).toFixed(1)} 秒`;
}

function parseTodayDate(todayStr) {
  const m = String(todayStr || "").match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/);
  if (m) {
    return { year: Number(m[1]), month: Number(m[2]), day: Number(m[3]) };
  }
  const bj = new Date(Date.now() + 8 * 3600 * 1000);
  return {
    year: bj.getUTCFullYear(),
    month: bj.getUTCMonth() + 1,
    day: bj.getUTCDate(),
  };
}

function shouldRandomSkipToday(monthDays, todayStr) {
  if (isFastDebugMode()) return false;
  const signed = Number(monthDays || 0);
  if (!Number.isFinite(signed) || signed >= MONTHLY_SIGN_TARGET) return false;
  const { year, month, day } = parseTodayDate(todayStr);
  if (day > RANDOM_SKIP_MAX_DAY) return false;
  const daysInMonth = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const daysLeftInMonth = daysInMonth - day + 1;
  const remainingNeeded = MONTHLY_SIGN_TARGET - signed;
  const bufferDays = daysLeftInMonth - remainingNeeded;
  if (bufferDays < MIN_BUFFER_DAYS) return false;
  return Math.random() < RANDOM_SKIP_RATE;
}

function formatPointValue(val) {
  if (val === undefined || val === null || val === "") return "";
  const num = Number(val);
  if (!Number.isFinite(num)) return String(val);
  return Number.isInteger(num) ? String(num) : String(Math.trunc(num));
}

function formatPointText(integration, levelIntegration) {
  const mainPt = formatPointValue(integration);
  if (!mainPt) return "";
  let text = `可用积分 ${mainPt}`;
  const levelPt = formatPointValue(levelIntegration);
  if (levelPt) {
    text += `（成长值 ${levelPt}）`;
  }
  return text;
}

async function humanPause(minMs, maxMs, label) {
  if (isFastDebugMode()) return;
  const ms = randomInt(minMs, maxMs);
  if (label) {
    $.log(`${label}，随机等待 ${formatWaitDuration(ms)}...`);
  }
  await $.wait(ms);
}

const $ = new Env(SCRIPT_NAME);

!(async () => {
  if (typeof $request !== "undefined") {
    captureToken();
    return;
  }
  await runAllAccounts();
})()
  .catch((err) => {
    $.log(`❌ 脚本执行异常: ${err && err.stack ? err.stack : err}`);
  })
  .finally(() => {
    $.done();
  });

function normalizeToken(raw) {
  if (!raw || typeof raw !== "string") return "";
  return raw.trim().replace(/^Bearer\s+/i, "").trim();
}

function decodeJwtPayload(token) {
  try {
    const parts = token.split(".");
    if (parts.length < 2) return null;
    let b64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    while (b64.length % 4 !== 0) b64 += "=";
    let jsonStr = "";
    if (typeof Buffer !== "undefined") {
      jsonStr = Buffer.from(b64, "base64").toString("utf8");
    } else if (typeof atob === "function") {
      jsonStr = decodeURIComponent(escape(atob(b64)));
    } else {
      jsonStr = base64DecodeUtf8(b64);
    }
    return JSON.parse(jsonStr);
  } catch (_) {
    return null;
  }
}

function base64DecodeUtf8(b64) {
  const chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  let str = "";
  let buffer = 0;
  let bits = 0;
  for (let i = 0; i < b64.length; i++) {
    const c = b64.charAt(i);
    if (c === "=") break;
    const idx = chars.indexOf(c);
    if (idx < 0) continue;
    buffer = (buffer << 6) | idx;
    bits += 6;
    if (bits >= 8) {
      bits -= 8;
      str += String.fromCharCode((buffer >> bits) & 0xff);
    }
  }
  try {
    return decodeURIComponent(escape(str));
  } catch (_) {
    return str;
  }
}

function formatExpiry(expSec) {
  if (!expSec || !Number.isFinite(Number(expSec))) return "";
  const d = new Date(Number(expSec) * 1000);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function splitTokens(raw) {
  if (!raw || typeof raw !== "string") return [];
  const list = raw
    .split(/[\n@&]+/)
    .map((item) => normalizeToken(item))
    .filter((item) => item.length >= 20 && item.includes("."));
  return Array.from(new Set(list));
}

function getHeaderInsensitive(headers, name) {
  if (!headers || typeof headers !== "object") return "";
  const target = name.toLowerCase();
  for (const key of Object.keys(headers)) {
    if (key.toLowerCase() === target) {
      return headers[key] || "";
    }
  }
  return "";
}

function captureToken() {
  const headers = ($request && $request.headers) || {};
  const auth = normalizeToken(getHeaderInsensitive(headers, "Authorization"));
  if (!auth || auth.length < 20 || !auth.includes(".")) {
    $.log("未在请求头中发现有效的 Authorization JWT，跳过");
    return;
  }

  const incomingPayload = decodeJwtPayload(auth);
  const incomingUid = incomingPayload && incomingPayload.userId ? String(incomingPayload.userId) : "";
  const existingList = splitTokens($.getdata(CK_KEY) || "");

  if (existingList.includes(auth)) {
    $.log("Token 未变化，跳过重复写入");
    return;
  }

  let updated = false;
  const nextList = [];
  for (const item of existingList) {
    const payload = decodeJwtPayload(item);
    const uid = payload && payload.userId ? String(payload.userId) : "";
    if (incomingUid && uid && uid === incomingUid) {
      nextList.push(auth);
      updated = true;
    } else {
      nextList.push(item);
    }
  }
  if (!updated) {
    nextList.push(auth);
  }

  $.setdata(nextList.join("\n"), CK_KEY);
  const expText = incomingPayload && incomingPayload.exp ? `，有效期至 ${formatExpiry(incomingPayload.exp)}` : "";
  const actionText = updated ? "更新" : "新增";
  $.msg(
    SCRIPT_NAME,
    `${actionText} Token 成功（共 ${nextList.length} 个账号）`,
    `已写入 ${CK_KEY}${expText}`
  );
}

function buildHeaders(token, contentType) {
  const ct = contentType || "application/json";
  const headers = {
    Authorization: token,
    "content-type": ct,
    Referer: DEFAULT_REFERER,
    "User-Agent": DEFAULT_UA,
  };
  if (ct === "application/json") {
    headers.charset = "utf-8";
  }
  return headers;
}

async function apiRequest(method, path, token, body, contentType) {
  const url = `${BASE_URL}${path}`;
  const headers = buildHeaders(token, contentType);
  const options = { url, headers };
  if (method === "POST") {
    options.body = typeof body === "string" ? body : "";
  }
  const resp = await $.httpRequest(method, options);
  let data = null;
  try {
    data = JSON.parse(resp.body || "{}");
  } catch (err) {
    throw new Error(`接口 ${path} 返回非 JSON（HTTP ${resp.statusCode}）: ${(resp.body || "").slice(0, 120)}`);
  }
  return { statusCode: resp.statusCode, data };
}

async function runSingleAccount(token, index) {
  const tag = `账号 ${index + 1}`;
  let activeToken = token;
  let displayName = tag;
  let tokenRefreshed = false;

  // 1. 刷新/校验 Token 并获取用户信息
  const refreshResp = await apiRequest("POST", "/login/refreshToken", activeToken, "{}", "application/json");
  const refreshJson = refreshResp.data || {};
  if (refreshJson.code !== 200 || !refreshJson.success || !refreshJson.data) {
    const reason = refreshJson.msg || `code=${refreshJson.code || refreshResp.statusCode}`;
    return {
      ok: false,
      token: activeToken,
      tokenRefreshed: false,
      summary: `❌【${tag}】Token 校验失败（${reason}），请重新打开长安服务中心小程序获取`,
    };
  }

  const refreshData = refreshJson.data;
  if (refreshData.token && normalizeToken(refreshData.token)) {
    const nextToken = normalizeToken(refreshData.token);
    if (nextToken !== activeToken) {
      activeToken = nextToken;
      tokenRefreshed = true;
    }
  }
  const userVO = refreshData.caUserVO || {};
  if (userVO.name) {
    displayName = String(userVO.name);
  } else if (userVO.username) {
    displayName = String(userVO.username);
  }

  const notes = [];
  const jwtPayload = decodeJwtPayload(activeToken);
  if (jwtPayload && jwtPayload.exp) {
    const daysLeft = Math.floor((Number(jwtPayload.exp) * 1000 - Date.now()) / 86400000);
    if (daysLeft <= 3) {
      notes.push(`⚠️ Token 剩余约 ${Math.max(daysLeft, 0)} 天过期，请近期打开小程序刷新`);
    }
  }

  // 2. 查询当前签到状态
  await humanPause(1200, 2800);
  const infoResp = await apiRequest("GET", "/sign/getSignInfo", activeToken);
  const infoJson = infoResp.data || {};
  if (infoJson.code !== 200 || !infoJson.success || !infoJson.data) {
    const reason = infoJson.msg || `code=${infoJson.code || infoResp.statusCode}`;
    return {
      ok: false,
      token: activeToken,
      tokenRefreshed,
      summary: `❌【${displayName}】查询签到状态失败（${reason}）`,
    };
  }

  const signInfo = infoJson.data;
  if (signInfo.hasActiveActivity === false) {
    return {
      ok: false,
      token: activeToken,
      tokenRefreshed,
      summary: `⚠️【${displayName}】当前暂无有效签到活动`,
    };
  }

  let statusText = "";
  let monthDays = signInfo.monthSignDays;
  let continuousDays = signInfo.continuousSignDays;
  let totalDays = signInfo.totalSignDays;
  let lotteryChance = Number(signInfo.todayRemainLotteryChance || 0);
  let didSign = false;
  let skippedSign = false;

  // 3. 如未签到则按月度目标与自然作息策略决定是否执行签到
  if (signInfo.signedToday) {
    statusText = "今日已签到";
  } else if (Number(monthDays || 0) >= MONTHLY_SIGN_TARGET) {
    skippedSign = true;
    statusText = "本月已达标，跳过签到";
  } else if (shouldRandomSkipToday(monthDays, signInfo.today)) {
    skippedSign = true;
    statusText = "今日随机休签";
  } else {
    await humanPause(1500, 3500);
    const signResp = await apiRequest(
      "POST",
      "/sign/doSign",
      activeToken,
      "",
      "application/x-www-form-urlencoded"
    );
    const signJson = signResp.data || {};
    if (signJson.code !== 200 || !signJson.success) {
      const reason = signJson.msg || `code=${signJson.code || signResp.statusCode}`;
      return {
        ok: false,
        token: activeToken,
        tokenRefreshed,
        summary: `❌【${displayName}】签到失败（${reason}）`,
      };
    }

    didSign = true;
    const signData = signJson.data || {};
    monthDays = signData.monthSignDays ?? monthDays;
    continuousDays = signData.continuousDays ?? continuousDays;
    totalDays = signData.totalSignDays ?? totalDays;

    const reward = signData.reward || {};
    const rewardParts = [];
    if (Number(reward.memberPoint || 0) > 0) rewardParts.push(`+${reward.memberPoint} 积分`);
    if (Number(reward.levelPoint || 0) > 0) rewardParts.push(`+${reward.levelPoint} 成长值`);
    if (Number(reward.lotteryChance || 0) > 0) {
      lotteryChance = Math.max(lotteryChance, Number(reward.lotteryChance));
      rewardParts.push(`+${reward.lotteryChance} 次盲盒机会`);
    }
    statusText = rewardParts.length ? `签到成功（${rewardParts.join("，")}）` : "签到成功";
  }

  // 4. 获取当前会员积分（跳过签到时优先复用 refreshToken 返回数据，减少多余请求）
  let pointText = "";
  if (skippedSign) {
    pointText = formatPointText(userVO.memberPoints, userVO.ratingPoints);
  }
  if (!pointText) {
    await humanPause(1000, 2200);
    try {
      const pointResp = await apiRequest("GET", "/crm/getMemberPoint", activeToken);
      const pointData = pointResp.data && pointResp.data.data;
      if (pointData && pointData.integration !== undefined) {
        pointText = formatPointText(pointData.integration, pointData.levelIntegration);
      }
    } catch (err) {
      $.log(`【${displayName}】查询积分失败: ${err.message || err}`);
    }
  }

  // 签到后复查一次签到信息，确认当日盲盒剩余次数
  if (didSign) {
    await humanPause(800, 1800);
    try {
      const postInfoResp = await apiRequest("GET", "/sign/getSignInfo", activeToken);
      const postData = postInfoResp.data && postInfoResp.data.data;
      if (postData) {
        monthDays = postData.monthSignDays ?? monthDays;
        continuousDays = postData.continuousSignDays ?? continuousDays;
        totalDays = postData.totalSignDays ?? totalDays;
        lotteryChance = Math.max(lotteryChance, Number(postData.todayRemainLotteryChance || 0));
      }
    } catch (_) {
      // ignore secondary query failure
    }
  }

  if (lotteryChance > 0 || (didSign && Number(monthDays) === MONTHLY_SIGN_TARGET)) {
    notes.push("🎁 已达标可开盲盒（当日有效，过期作废），请尽快打开「长安服务中心」小程序手动抽取！");
  }

  const dayText = `本月 ${monthDays ?? "-"} 天 / 连续 ${continuousDays ?? "-"} 天 / 累计 ${totalDays ?? "-"} 天`;
  const mainLine = `✅【${displayName}】${statusText} | ${dayText}${pointText ? ` | ${pointText}` : ""}`;
  return {
    ok: true,
    token: activeToken,
    tokenRefreshed,
    summary: notes.length ? `${mainLine}\n${notes.join("\n")}` : mainLine,
  };
}

async function runAllAccounts() {
  const rawToken = $.isNode() ? process.env[CK_KEY] || "" : $.getdata(CK_KEY) || "";
  const tokens = splitTokens(rawToken);
  if (!tokens.length) {
    const msg = `未读取到 ${CK_KEY}，请先在圈 X 开启重写并打开「长安服务中心」小程序抓取 Token`;
    $.log(`⚠️ ${msg}`);
    await $.notify(SCRIPT_NAME, msg);
    return;
  }

  $.log(`共加载 ${tokens.length} 个账号，准备执行每日签到...`);
  if ($.isNode()) {
    await humanPause(NODE_STARTUP_DELAY_MIN_MS, NODE_STARTUP_DELAY_MAX_MS, "错峰启动");
  } else {
    await humanPause(800, 2500, "错峰启动");
  }
  const summaries = [];
  const updatedTokens = [];
  let anyRefreshed = false;

  for (let i = 0; i < tokens.length; i++) {
    if (i > 0) {
      await humanPause(2000, 5000);
    }
    try {
      const result = await runSingleAccount(tokens[i], i);
      summaries.push(result.summary);
      updatedTokens.push(result.token);
      if (result.tokenRefreshed) anyRefreshed = true;
      $.log(result.summary);
    } catch (err) {
      const errLine = `❌【账号 ${i + 1}】执行异常: ${err && err.message ? err.message : err}`;
      summaries.push(errLine);
      updatedTokens.push(tokens[i]);
      $.log(errLine);
    }
  }

  if (!$.isNode() && anyRefreshed) {
    $.setdata(updatedTokens.join("\n"), CK_KEY);
    $.log("已将续期后的新 Token 写回本地存储");
  }

  await $.notify(SCRIPT_NAME, summaries.join("\n"));
}

function Env(name) {
  this.name = name;
  this.isNode = () => typeof module !== "undefined" && !!module.exports;
  this.isQuanX = () => typeof $task !== "undefined";
  this.isSurge = () => typeof $httpClient !== "undefined" && typeof $loon === "undefined";
  this.isLoon = () => typeof $loon !== "undefined";

  this.log = (msg) => {
    console.log(`[${this.name}] ${msg}`);
  };

  this.wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  this.getdata = (key) => {
    if (this.isQuanX()) return $prefs.valueForKey(key);
    if (this.isSurge() || this.isLoon()) return $persistentStore.read(key);
    if (this.isNode()) return process.env[key];
    return "";
  };

  this.setdata = (val, key) => {
    if (this.isQuanX()) return $prefs.setValueForKey(val, key);
    if (this.isSurge() || this.isLoon()) return $persistentStore.write(val, key);
    return false;
  };

  this.msg = (title, subtitle = "", body = "") => {
    if (this.isQuanX()) {
      $notify(title, subtitle, body);
    } else if (this.isSurge() || this.isLoon()) {
      $notification.post(title, subtitle, body);
    } else {
      console.log(`\n=== ${title} ===\n${subtitle ? subtitle + "\n" : ""}${body}`);
    }
  };

  this.notify = async (title, body) => {
    if (this.isNode()) {
      let notifier = null;
      for (const candidate of ["./sendNotify", "../sendNotify"]) {
        try {
          notifier = require(candidate);
          break;
        } catch (_) {
          // try next path
        }
      }
      if (notifier && typeof notifier.sendNotify === "function") {
        await notifier.sendNotify(title, body);
        return;
      }
    }
    this.msg(title, "", body);
  };

  this.httpRequest = (method, options) => {
    const reqMethod = String(method || "GET").toUpperCase();
    if (this.isQuanX()) {
      return $task
        .fetch({
          url: options.url,
          method: reqMethod,
          headers: options.headers || {},
          body: options.body,
        })
        .then((resp) => ({
          statusCode: resp.statusCode || resp.status || 0,
          headers: resp.headers || {},
          body: resp.body || "",
        }));
    }
    if (this.isSurge() || this.isLoon()) {
      return new Promise((resolve, reject) => {
        const fn = reqMethod === "POST" ? $httpClient.post : $httpClient.get;
        fn(
          { url: options.url, headers: options.headers || {}, body: options.body },
          (err, resp, body) => {
            if (err) return reject(err);
            resolve({
              statusCode: (resp && (resp.status || resp.statusCode)) || 0,
              headers: (resp && resp.headers) || {},
              body: body || "",
            });
          }
        );
      });
    }
    if (this.isNode()) {
      const https = require("https");
      const http = require("http");
      const zlib = require("zlib");
      return new Promise((resolve, reject) => {
        const parsed = new URL(options.url);
        const client = parsed.protocol === "http:" ? http : https;
        const headers = Object.assign({ "Accept-Encoding": "gzip, deflate, br" }, options.headers || {});
        const bodyBuf =
          reqMethod === "POST" && options.body !== undefined
            ? Buffer.from(String(options.body), "utf8")
            : null;
        if (bodyBuf !== null) {
          headers["Content-Length"] = String(bodyBuf.length);
        }
        const req = client.request(
          {
            protocol: parsed.protocol,
            hostname: parsed.hostname,
            port: parsed.port || (parsed.protocol === "http:" ? 80 : 443),
            path: `${parsed.pathname}${parsed.search}`,
            method: reqMethod,
            headers,
            timeout: 15000,
          },
          (res) => {
            const chunks = [];
            res.on("data", (chunk) => chunks.push(chunk));
            res.on("end", () => {
              const rawBuf = Buffer.concat(chunks);
              const enc = String((res.headers && res.headers["content-encoding"]) || "").toLowerCase();
              const finish = (err, outBuf) => {
                if (err) return reject(err);
                resolve({
                  statusCode: res.statusCode || 0,
                  headers: res.headers || {},
                  body: outBuf.toString("utf8"),
                });
              };
              if (enc === "gzip") {
                zlib.gunzip(rawBuf, finish);
              } else if (enc === "deflate") {
                zlib.inflate(rawBuf, finish);
              } else if (enc === "br" && typeof zlib.brotliDecompress === "function") {
                zlib.brotliDecompress(rawBuf, finish);
              } else {
                finish(null, rawBuf);
              }
            });
          }
        );
        req.on("timeout", () => {
          req.destroy(new Error(`请求超时: ${options.url}`));
        });
        req.on("error", reject);
        if (bodyBuf !== null) {
          req.write(bodyBuf);
        }
        req.end();
      });
    }
    return Promise.reject(new Error("不支持的运行环境"));
  };

  this.done = (val = {}) => {
    if (this.isQuanX() || this.isSurge() || this.isLoon()) {
      $done(val);
    }
  };
}
