import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "미세먼지 정보",
  description: "지역별 미세먼지와 외출 팁을 제공하고, 지역 이름으로 미세먼지를 검색할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
