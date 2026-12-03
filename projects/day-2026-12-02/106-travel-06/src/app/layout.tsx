import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 자전거 국토종주 여행 일지",
  description: "자전거 여행 코스와 숙소 기록을 공유하고, 코스 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 여행 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
