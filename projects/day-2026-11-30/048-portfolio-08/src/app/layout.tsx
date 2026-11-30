import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "웨딩 촬영 포트폴리오",
  description: "웨딩 촬영 사진과 촬영 후기를 올리고, 촬영 장소 이름으로 검색할 수 있다. 방문자가 사진에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
