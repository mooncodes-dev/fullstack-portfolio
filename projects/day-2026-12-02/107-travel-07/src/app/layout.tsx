import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "캠핑카 여행 일지",
  description: "캠핑카 여행지와 차박 명소를 공유하고, 장소 이름으로 검색할 수 있다. 방문자가 여행기에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
