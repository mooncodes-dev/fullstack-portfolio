import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "변산반도 여행 페이지",
  description: "변산반도의 해안과 절경을 기록하고, 장소 이름으로 검색할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
