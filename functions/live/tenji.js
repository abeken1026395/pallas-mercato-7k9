// 当日の展示の配り口（ページから・人間確認の関門を通る）。中身は edge/tenji.mjs
import { onTenjiGet } from "../../edge/tenji.mjs";
export const onRequest = (context) => onTenjiGet(context);
