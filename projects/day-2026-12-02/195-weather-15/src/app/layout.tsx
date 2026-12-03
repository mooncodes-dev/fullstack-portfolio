import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "야외 결혼식 날씨 정보",
  description: "야외 결혼식장 날씨와 준비 팁을 제공하고, 장소 이름으로 날씨를 검색할 수 있다. 회원가입과 로그인으로 나만의 예식 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
