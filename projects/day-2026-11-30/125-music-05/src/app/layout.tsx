import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "인디 밴드 소개 사이트",
  description: "인디 밴드와 공연 정보를 소개하고, 밴드 이름으로 검색할 수 있다. 방문자가 밴드에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
