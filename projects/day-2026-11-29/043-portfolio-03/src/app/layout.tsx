import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "가구 디자이너 포트폴리오",
  description: "디자인한 가구와 제작 과정을 보여주고, 가구 이름으로 검색할 수 있다. 방문자가 가구에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
