import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "로고 디자인 포트폴리오",
  description: "디자인한 로고와 브랜드 아이덴티티를 정리하고, 브랜드 이름으로 검색할 수 있다. 방문자가 로고에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
