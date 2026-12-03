import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "출근길 날씨 정보",
  description: "출근길 날씨와 옷차림 팁을 제공하고, 지역 이름으로 날씨를 검색할 수 있다. 방문자가 날씨 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
