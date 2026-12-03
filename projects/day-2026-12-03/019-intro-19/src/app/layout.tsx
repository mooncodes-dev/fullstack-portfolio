import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "택시 기사의 자기소개 페이지",
  description: "택시 기사 경험과 도시 이야기를 소개하고, 장소 이름으로 검색할 수 있다. 방문자가 이야기에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
