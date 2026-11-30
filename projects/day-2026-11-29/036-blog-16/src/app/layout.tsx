import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 집밥 반찬 연구 블로그",
  description: "집밥 반찬의 레시피와 맛 조절법을 연구하고, 반찬 이름으로 글을 검색할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
