import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "사진 여행 일지",
  description: "사진 찍기 좋은 여행지와 출사 기록을 공유하고, 장소 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 출사 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
