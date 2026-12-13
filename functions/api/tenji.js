// 当日の展示の受け口（PC から）。中身は edge/tenji.mjs
import { onTenjiPost } from "../../edge/tenji.mjs";
export const onRequest = (context) => onTenjiPost(context);
