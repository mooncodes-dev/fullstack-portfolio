import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "시장 골목 먹거리 여행 일지 사이트",
  description: "여행지 시장 골목 먹거리와 노포를 공유하고, 시장 이름으로 일지를 검색할 수 있다. 방문자가 일지에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
