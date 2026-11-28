import {request} from '../api.js';
import {actionForm} from '../controls.js';
import {el} from '../dom.js';
import {dataView, status, titleBlock} from '../widgets.js';

const page = {
  "title": "白蚁实见点数 · 初点与复点",
  "module": "实见登记复核",
  "caption": "白蚁实见登记与点数复核",
  "detail": "用该房更早的已入账实见估计当天白蚁数；偏离留出 MAE 三倍或样本不足则留待另一人凭原照片复点。待复点单据遮蔽初点数，复点分歧由复核员定数。",
  "path": "/termite_sightings",
  "columns": [
    {"name": "code", "label": "单号"},
    {"name": "room_code", "label": "房间"},
    {"name": "visit_day", "label": "实见日期"},
    {"name": "photo_receipt", "label": "原照片回执"},
    {"name": "initial_count", "label": "初点数"},
    {"name": "recount_count", "label": "复点数"},
    {"name": "final_count", "label": "入账数"},
    {"name": "estimate", "label": "当天估计"},
    {"name": "holdout_mae", "label": "留出 MAE"},
    {"name": "sample_size", "label": "拟合样本"},
    {"name": "status", "label": "处理状态"},
    {"name": "desk_note", "label": "备注"}
  ],
  "layout": "stack",
  "view": "table",
  "actions": [
    {
      "name": "register_sighting",
      "label": "登记现场实见点数",
      "path": "/termite_sightings/register",
      "fields": [
        {"name": "code", "label": "实见单号", "kind": "text", "initial": "TS-QA-1"},
        {"name": "room_code", "label": "房间编号", "kind": "text", "initial": "ROOM-22"},
        {"name": "visit_day", "label": "实见日期", "kind": "text", "initial": "2090-04-16"},
        {"name": "count", "label": "现场点数", "kind": "int", "initial": 18},
        {"name": "photo_receipt", "label": "照片回执", "kind": "text", "initial": "PHOTO-QA-1"},
        {"name": "desk_note", "label": "现场备注", "kind": "text", "initial": "进房实见点数"}
      ],
      "help": "系统用该房更早的已入账实见估计当天数量；偏离留出 MAE 三倍或样本不足会自动转为待复点。",
      "roles": ["operator", "reviewer"],
      "success": "已登记"
    },
    {
      "name": "recount_sighting",
      "label": "凭原照片复点",
      "path": "/termite_sightings/recount",
      "fields": [
        {"name": "code", "label": "待复点单号", "kind": "text", "initial": "TS-22-HOLD"},
        {"name": "photo_receipt", "label": "原照片回执", "kind": "text", "initial": "PHOTO-TS-22-HOLD"},
        {"name": "recount_count", "label": "复点点数", "kind": "int", "initial": 47}
      ],
      "help": "须由初点人之外的另一人复点；交卷前看不到初点数。两次点数相同即入账，分歧转复核员。",
      "roles": ["operator", "reviewer"],
      "success": "复点已提交"
    },
    {
      "name": "adjudicate_sighting",
      "label": "复核员定数",
      "path": "/termite_sightings/adjudicate",
      "fields": [
        {"name": "code", "label": "分歧单号", "kind": "text", "initial": "TS-QA-1"},
        {"name": "final_count", "label": "裁定入账数", "kind": "int", "initial": 45}
      ],
      "help": "仅复核员可对复点分歧的单据裁定最终入账数。",
      "roles": ["reviewer"],
      "success": "已定数入账"
    }
  ]
};

export const {title} = page;
export const key = "termite_sightings";

async function statusBoard() {
  const board = el('section', {class: 'visit-docket', 'aria-label': '处理状态工作台'});
  try {
    const overview = await request('/termite_sightings/status');
    const chips = Object.entries(overview.by_status)
      .map(([state, n]) => el('li', {}, el('strong', {}, state), el('span', {}, ' ' + n + ' 单')));
    board.append(
      el('h2', {}, '处理状态工作台'),
      el('p', {}, '共 ' + overview.total + ' 单 · 当日窗口 ' + (overview.window_held ? '被待定记录占用' : '空闲')),
      el('ul', {class: 'status-chips'}, chips),
    );
    if (overview.pending.length) {
      board.append(el('p', {class: 'status'}, '待定（不参与拟合、不作复约凭证）：' +
        overview.pending.map(p => p.code + '（' + p.status + '）').join(' · ')));
    }
  } catch (error) {
    board.append(status(error.message, 'error'));
  }
  return board;
}

export async function render(root, role) {
  const panel = el('section', {class: 'ledger', 'aria-label': page.caption});
  const refresh = async () => {
    try {
      const [rows, board] = await Promise.all([request(page.path), statusBoard()]);
      root.querySelector('.visit-docket')?.replaceWith(board);
      panel.replaceChildren(el('h2', {}, page.caption), dataView(rows, page.columns, page.view));
    } catch (error) {
      panel.replaceChildren(status(error.message, 'error'));
    }
  };
  const board = await statusBoard();
  const actions = page.actions.filter(x => x.roles.includes(role));
  root.replaceChildren(
    titleBlock(page.module, page.title, page.detail),
    el('div', {class: 'work ' + page.layout},
      el('div', {}, board, panel),
      actions.length ? el('section', {class: 'actions'}, actions.map(x => actionForm(x, refresh))) : null));
  return refresh();
}
