import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "꽃가루 농도 정보 사이트",
  description: "꽃가루 농도와 알레르기 정보를 알려주고, 방문자가 날씨 기록에 좋아요를 누를 수 있다. 지역 이름으로 날씨 기록을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
